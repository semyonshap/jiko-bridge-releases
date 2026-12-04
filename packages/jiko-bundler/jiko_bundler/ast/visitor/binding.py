"""Binding collection without symtable: scopes are tracked while walking the AST."""

import ast

from ...model import Binding, Module

_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


class BindingVisitor(ast.NodeVisitor):
    """Records what a module binds, references and shadows."""

    def __init__(self, module: Module) -> None:
        self.module = module
        self.namespace = module.namespace
        self._depth = 0

    def run(self) -> None:
        """Walk the module and reject bindings a flat bundle cannot carry."""
        self.visit(self.module.tree)
        for name in self.namespace.aliases:
            if name in self.namespace.bindings:
                self.module.fail(self.module.tree, f"Local module alias {name!r} is rebound.")

    def visit(self, node: ast.AST):
        """Track whether the node is nested inside a function, lambda or class."""
        if isinstance(node, _SCOPES):
            self._depth += 1
            try:
                return super().generic_visit(node)
            finally:
                self._depth -= 1
        return super().visit(node)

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
        else:
            self.namespace.shadowed.add(name)
        if name in self.namespace.aliases:
            self.module.fail(self.module.tree, f"Module alias {name!r} is shadowed.")


def collect(module: Module) -> None:
    """Fill the module namespace from its tree."""
    BindingVisitor(module).run()


def nested_imports(module: Module) -> set[str]:
    """Names bound by imports that are not direct module-body imports."""
    found: set[str] = set()
    for node in ast.walk(module.tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found |= _bound(node)
    direct: set[str] = set()
    for node in module.tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            direct |= _bound(node)
    return found - direct


def _bound(node: ast.Import | ast.ImportFrom) -> set[str]:
    """Names one import statement binds."""
    if isinstance(node, ast.Import):
        return {alias.asname or alias.name.split(".")[0] for alias in node.names}
    return {alias.asname or alias.name for alias in node.names if alias.name != "*"}
