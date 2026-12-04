"""Binding collection without symtable: scopes are tracked while walking the AST."""

import ast

from ...model import Binding, Module
from ..utils import bound_by_import, is_import


class BindingVisitor(ast.NodeVisitor):
    """Records what a module binds, references and shadows."""

    def __init__(self, module: Module) -> None:
        self.module = module
        self.namespace = module.namespace
        self._depth = 0

    def run(self) -> None:
        """Walk the module and reject bindings a flat bundle cannot carry."""
        self.visit(self.module.tree)
        for name in self.namespace.module_aliases:
            if name in self.namespace.bindings:
                self.module.fail(self.module.tree, f"Local module alias {name!r} is rebound.")

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """Bind the function name at module level, then enter its scope."""
        self._name(node.name, ast.Store())
        self._scoped(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        """Bind the coroutine name at module level, then enter its scope."""
        self._name(node.name, ast.Store())
        self._scoped(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        """Bind the class name at module level, then enter its scope."""
        self._name(node.name, ast.Store())
        self._scoped(node)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        """Enter a lambda scope."""
        self._scoped(node)

    def _scoped(self, node: ast.AST) -> None:
        """Visit a node whose body raises the scope depth."""
        self._depth += 1
        try:
            self.generic_visit(node)
        finally:
            self._depth -= 1

    def visit_Name(self, node: ast.Name) -> None:
        """Module-level names bind; nested reads reference, nested writes shadow."""
        self._name(node.id, node.ctx)
        self.generic_visit(node)

    def visit_arg(self, node: ast.arg) -> None:
        """A parameter is a local name of the enclosing scope."""
        self._name(node.arg, ast.Store())
        self.generic_visit(node)

    def _name(self, name: str, ctx: ast.expr_context) -> None:
        """Classify one occurrence of a name by scope depth and context."""
        if self._depth == 0:
            if not isinstance(ctx, ast.Load):
                self.namespace.bindings[name] = Binding.definition(self.module.name, name)
            return
        if isinstance(ctx, ast.Load):
            self.namespace.references.add(name)
            return
        self.namespace.shadowed.add(name)
        if name in self.namespace.module_aliases:
            self.module.fail(self.module.tree, f"Module alias {name!r} is shadowed.")
        binding = self.namespace.binding(name)
        if binding is not None and binding.is_definition:
            self.module.fail(self.module.tree, f"Module-level definition {name!r} is shadowed.")


def nested_imports(module: Module) -> set[str]:
    """Names bound by imports that are not direct module-body imports."""
    found = {
        name for node in ast.walk(module.tree) if is_import(node) for name in bound_by_import(node)
    }
    direct = {
        name for node in module.tree.body if is_import(node) for name in bound_by_import(node)
    }
    return found - direct
