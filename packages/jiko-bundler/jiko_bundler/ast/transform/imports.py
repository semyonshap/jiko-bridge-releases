"""Import resolution: turns import statements into dependencies, aliases and links."""

import ast
import importlib.util

from ...constants import PACKAGE_INIT, TYPE_CHECKING
from ...model import Binding, Module
from ...utils import bound_by_import, is_future_import, is_guard


class ImportsTransform(ast.NodeTransformer):
    """Resolves a module's imports against the source roots it was loaded from."""

    def __init__(self, source, module: Module) -> None:
        self.source = source
        self.module = module
        self._scope = 0
        self._guarded = 0

    def resolve(self) -> None:
        """Rewrite the module tree in place, top-level imports first."""
        self.visit(self.module.tree)
        self.module.typing_names = self.typing_names

    def visit_If(self, node: ast.If) -> ast.If:
        """Treat imports inside a TYPE_CHECKING block as typing-only."""
        guarded = is_guard(node, TYPE_CHECKING)
        self._guarded += guarded
        try:
            self.generic_visit(node)
        finally:
            self._guarded -= guarded
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        """Enter a nested function scope."""
        return self._scoped(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        """Enter a nested coroutine scope."""
        return self._scoped(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        """Enter a nested class scope."""
        return self._scoped(node)

    def visit_Lambda(self, node: ast.Lambda) -> ast.Lambda:
        """Enter a lambda scope."""
        return self._scoped(node)

    def visit_Import(self, node: ast.Import) -> list[ast.stmt]:
        """Resolve module-level absolute imports; nested copies stay untouched."""
        if self._scope:
            return [node]
        return [retained] if (retained := self._module(node)) else []

    def visit_ImportFrom(self, node: ast.ImportFrom) -> list[ast.stmt]:
        """Dispatch a 'from' import to the future, typing, nested or local rule."""
        if is_future_import(node):
            self._future(node)
            return []
        if not self._guarded:
            return self._from(node) if not self._scope else self._nested_import(node)
        self._typing_import(node)
        return [node]

    @property
    def typing_names(self) -> set[str]:
        """Names bound only by imports under a TYPE_CHECKING guard."""
        return {
            name
            for block in ast.walk(self.module.tree)
            if is_guard(block, TYPE_CHECKING)
            for statement in block.body
            if isinstance(statement, (ast.Import, ast.ImportFrom))
            for name in bound_by_import(statement)
        }

    def _scoped(self, node):
        """Visit the children of a node that opens a new scope."""
        self._scope += 1
        try:
            self.generic_visit(node)
        finally:
            self._scope -= 1
        return node

    def _module(self, node: ast.Import) -> ast.Import | None:
        """Resolve 'import a.b as c': local modules become aliases, the rest stays imported."""
        retained = [alias for alias in node.names if self._keep_module_alias(alias, node)]
        return ast.copy_location(ast.Import(names=retained), node) if retained else None

    def _from(self, node: ast.ImportFrom) -> list[ast.stmt]:
        """Resolve 'from base import x': local submodules become aliases, symbols re-export."""
        if any(alias.name == "*" for alias in node.names):
            self.module.fail(
                node, "Wildcard imports are unsupported; list imported symbols explicitly."
            )
        base = self._base_name(node)
        if all(self.source.locate(f"{base}.{alias.name}") is not None for alias in node.names):
            for alias in node.names:
                self._bind_local(f"{base}.{alias.name}", node, alias.asname or alias.name)
            return []
        if self.dependency(base, node) is False:
            if node.level:
                self.module.fail(node, f"Relative module not found: {base}")
            for alias in node.names:
                self.bind(
                    alias.asname or alias.name,
                    Binding.external(f"{base}.{alias.name}"),
                    node,
                )
            return [node]
        return [
            statement for alias in node.names for statement in self._reexport(base, alias, node)
        ]

    def _nested_import(self, node: ast.ImportFrom) -> list[ast.stmt]:
        """Reject local imports that a flat bundle cannot reproduce in a nested block."""
        if self.source.locate(self._base_name(node)) is not None:
            self.module.fail(node, "Local imports must be unconditional and at module level.")
        return [node]

    def _reexport(self, base: str, alias: ast.alias, node: ast.AST) -> list[ast.stmt]:
        """Bind one re-exported symbol, emitting an alias assignment only when renaming."""
        if self._bind_symbol(base, alias, node):
            return []
        if alias.asname and alias.asname != alias.name:
            return [
                ast.copy_location(
                    ast.Assign(
                        targets=[ast.Name(id=alias.asname, ctx=ast.Store())],
                        value=ast.Name(id=alias.name, ctx=ast.Load()),
                    ),
                    node,
                )
            ]
        return []

    def dependency(self, name: str, node: ast.AST) -> bool:
        """Include a local dependency; returns whether it was bundled."""
        if self.source.is_external(name):
            return False
        path = self.source.locate(name)
        if path is None:
            if "." in name and self.source.locate(name.split(".", maxsplit=1)[0]) is not None:
                self.module.fail(node, f"Local module not found: {name}")
            return False
        if name != self.module.name:
            self.module.dependencies.add(name)
        self.source.load_with_parents(name, path, self.module, node)
        return True

    def _base_name(self, node: ast.ImportFrom) -> str:
        """Resolve a relative import against the package that holds the module."""
        if not node.level:
            return node.module or ""
        package = (
            self.source.package_of(self.module.path)
            if self.module.path.name == PACKAGE_INIT
            else self.module.name.rpartition(".")[0]
        )
        if not package:
            self.module.fail(
                node, "Relative imports require a package module, not an entry script."
            )
        try:
            return importlib.util.resolve_name("." * node.level + (node.module or ""), package)
        except ImportError as error:
            self.module.fail(node, str(error))
        raise AssertionError("unreachable")

    def bind(self, name: str, value: Binding, node: ast.AST) -> None:
        """Record a binding without allowing ambiguous import reassignment."""
        bindings = self.module.namespace.bindings
        previous = bindings.get(name)
        if previous is not None and previous != value:
            self.module.fail(node, f"Rebinding imported name {name!r} is unsupported.")
        bindings[name] = value

    def _keep_module_alias(self, alias: ast.alias, node: ast.AST) -> bool:
        """Keep an external 'import' alias; a local module becomes a bundle alias instead."""
        bound = alias.asname or alias.name.split(".")[0]
        target = alias.name if alias.asname else bound
        if self.source.locate(alias.name) is not None:
            self.dependency(alias.name, node)
            self._register_alias(bound, target, node)
            return False
        self.bind(bound, Binding.external(target), node)
        return True

    def _register_alias(self, bound: str, target: str, node: ast.AST) -> None:
        """Remember a local module alias, rejecting conflicting redefinitions."""
        aliases = self.module.namespace.aliases
        if bound in aliases and aliases[bound] != target:
            self.module.fail(node, f"Conflicting local module alias {bound!r}.")
        aliases[bound] = target

    def _bind_local(self, target: str, node: ast.AST, bound: str | None = None) -> None:
        """Pull a local module in as a dependency and remember it as an alias."""
        self.dependency(target, node)
        self._register_alias(bound or target.rsplit(".", 1)[-1], target, node)

    def _bind_symbol(self, base: str, alias: ast.alias, node: ast.AST) -> bool:
        """Bind an imported symbol; True when it is a local submodule."""
        target = f"{base}.{alias.name}"
        if self.source.locate(target) is not None:
            self._bind_local(target, node, alias.asname or alias.name)
            return True
        self.bind(alias.asname or alias.name, Binding.local(base, alias.name), node)
        return False

    def _future(self, node: ast.ImportFrom) -> None:
        """Consume 'from __future__ import annotations', rejecting anything else."""
        if any(alias.name != "annotations" or alias.asname for alias in node.names):
            self.module.fail(node, "Only 'from __future__ import annotations' is supported.")

    def _typing_import(self, node: ast.ImportFrom) -> None:
        """Bundle a local import under TYPE_CHECKING without ordering or rewriting it."""
        name = self._base_name(node)
        path = self.source.locate(name)
        if path is not None:
            self.source.load_with_parents(name, path, self.module, node)


def resolve_all(source) -> None:
    """Resolve every module, including the ones discovered while resolving."""
    resolved: set[str] = set()
    while pending := [name for name in source.modules if name not in resolved]:
        for name in pending:
            ImportsTransform(source, source.modules[name]).resolve()
            resolved.add(name)
