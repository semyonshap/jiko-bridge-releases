"""Import resolution: turns import statements into dependencies, aliases and links."""

import ast
import importlib.util

from ..constants import PACKAGE_INIT
from ..model import Binding, Module
from ..utils import is_future_import, is_import, is_type_checking


class ImportResolver:
    """Resolves a module's imports against the source roots it was loaded from."""

    def __init__(self, source, module: Module) -> None:
        self.source = source
        self.module = module

    def resolve(self) -> None:
        """Rewrite the module tree in place, top-level imports first."""
        top_level = {id(item) for item in self.module.tree.body}
        self.module.tree.body = self._body(self.module.tree.body, top_level)

    def _body(self, body: list[ast.stmt], top_level: set[int]) -> list[ast.stmt]:
        """Resolve imports in one statement list, then descend into nested blocks."""
        result: list[ast.stmt] = []
        for statement in body:
            if is_import(statement):
                result.extend(self._import(statement, id(statement) in top_level))
                continue
            self._descend(statement, top_level)
            result.append(statement)
        return result

    def _descend(self, node: ast.AST, top_level: set[int]) -> None:
        """Resolve imports inside any nested block of a non-import statement."""
        for field, value in ast.iter_fields(node):
            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                setattr(node, field, self._body(value, top_level))
            elif field in ("handlers", "cases"):
                for item in value:
                    item.body = self._body(item.body, top_level)
            elif isinstance(value, ast.AST):
                self._descend(value, top_level)

    def _import(self, node: ast.Import | ast.ImportFrom, top_level: bool) -> list[ast.stmt]:
        """Dispatch one import statement to the right rule."""
        if is_type_checking(node):
            if isinstance(node, ast.ImportFrom):
                self._type_checking_import(node)
            return [node]
        if isinstance(node, ast.ImportFrom) and is_future_import(node):
            self._future(node)
            return []
        if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
            self.module.fail(
                node, "Wildcard imports are unsupported; list imported symbols explicitly."
            )
        if not top_level:
            if not isinstance(node, ast.ImportFrom):
                return [node]
            if self.source.locate(self._base_name(node)) is not None:
                self.module.fail(node, "Local imports must be unconditional and at module level.")
            return [node]
        if isinstance(node, ast.Import):
            return self._module(node)
        return self._from(node)

    def _module(self, node: ast.Import) -> list[ast.stmt]:
        """Resolve 'import a.b as c': local modules become aliases, the rest stays imported."""
        retained = []
        for alias in node.names:
            bound = alias.asname or alias.name.split(".")[0]
            target = alias.name if alias.asname else bound
            if self.source.locate(alias.name) is None:
                retained.append(alias)
                self.bind(bound, Binding.external(target), node)
                continue
            self.dependency(alias.name, node)
            self._register_alias(bound, target, node)
        return [ast.copy_location(ast.Import(names=retained), node)] if retained else []

    def _from(self, node: ast.ImportFrom) -> list[ast.stmt]:
        """Resolve 'from base import x': local submodules become aliases, symbols re-export."""
        base = self._base_name(node)
        if all(self.source.locate(f"{base}.{a.name}") is not None for a in node.names):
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
        replacement: list[ast.stmt] = []
        for alias in node.names:
            if not self._bind_symbol(base, alias, node):
                if alias.asname and alias.asname != alias.name:
                    replacement.append(
                        ast.copy_location(
                            ast.Assign(
                                targets=[ast.Name(id=alias.asname, ctx=ast.Store())],
                                value=ast.Name(id=alias.name, ctx=ast.Load()),
                            ),
                            node,
                        )
                    )
        return replacement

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

    def _type_checking_import(self, node: ast.ImportFrom) -> None:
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
            ImportResolver(source, source.modules[name]).resolve()
            resolved.add(name)
