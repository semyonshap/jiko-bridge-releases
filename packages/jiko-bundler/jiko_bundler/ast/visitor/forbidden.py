"""Rejection of constructs a flat bundle cannot reproduce."""

import ast
import re

from ...constants import DYNAMIC_CALLS, DYNAMIC_EXTERNALS, DYNAMIC_METHODS, ENTRY, MODULE_IDENTITY
from ...model import Binding, BindingKind, Module
from ..utils import is_main_guard

SYS_BINDING = Binding.external("sys")


class ForbiddenVisitor(ast.NodeVisitor):
    """Fails on constructs the flat bundle cannot reproduce."""

    def __init__(self, module: Module) -> None:
        self.module = module
        self._docstrings: set[str] = set()
        self._guarded = False

    def visit_Module(self, node: ast.Module) -> None:
        """Collect the docstrings of the tree, then visit its body."""
        self._collect_docstrings(node)
        self.generic_visit(node)

    def _collect_docstrings(self, node: ast.Module) -> None:
        """Record every docstring an owner node carries, without walking constants."""
        owners = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        for owner in ast.walk(node):
            if isinstance(owner, owners) and (text := ast.get_docstring(owner, clean=False)):
                self._docstrings.add(text)

    def visit_If(self, node: ast.If) -> None:
        """Track whether the current statement lives inside a __main__ guard."""
        if is_main_guard(node):
            self._guarded = True
            for statement in node.body + node.orelse:
                self.visit(statement)
            self._guarded = False
            return
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        """Reject module identity variables and unguarded entry __name__."""
        if node.id in MODULE_IDENTITY:
            self.module.fail(node, f"{node.id} depends on module identity and cannot be flattened.")
        if node.id == "__name__":
            if not isinstance(node.ctx, ast.Load):
                self.module.fail(node, "Reassigning __name__ is unsupported.")
            if self.module.name == ENTRY and not self._guarded:
                self.module.fail(node, "Entry __name__ requires a top-level __main__ guard.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        """Reject dynamic execution and aliased dynamic imports."""
        function = node.func
        if isinstance(function, ast.Name):
            if function.id in DYNAMIC_CALLS:
                self.module.fail(node, "Dynamic execution or namespace inspection unsupported")
            origin = self.module.namespace.bindings.get(function.id)
            if (
                origin is not None
                and origin.kind is BindingKind.EXTERNAL
                and origin.value in DYNAMIC_EXTERNALS
            ):
                self.module.fail(node, "Aliased dynamic imports/namespace inspection unsupported")
        if isinstance(function, ast.Attribute) and function.attr in DYNAMIC_CALLS | DYNAMIC_METHODS:
            self.module.fail(node, "Dynamic execution or namespace inspection unsupported")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        """Reject sys.modules, which no longer lists the flattened modules."""
        if (
            node.attr == "modules"
            and isinstance(node.value, ast.Name)
            and self.module.namespace.bindings.get(node.value.id) == SYS_BINDING
        ):
            self.module.fail(node, "sys.modules is unavailable for flattened local modules.")
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        """Reject strings that reference a local module by its dotted name."""
        if (
            isinstance(node.value, str)
            and node.value not in self._docstrings
            and self.module.namespace.aliases
        ):
            for alias in self.module.namespace.aliases:
                if re.search(rf"\b{re.escape(alias)}\.\w", node.value):
                    self.module.fail(
                        node, "String references to local module aliases are unsupported."
                    )
        self.generic_visit(node)

    def visit_Global(self, node: ast.Global) -> None:
        """Require a module-level binding before a global statement."""
        for name in node.names:
            if name not in self.module.namespace.bindings:
                self.module.fail(node, f"Declare global {name!r} at module level first.")
        self.generic_visit(node)
