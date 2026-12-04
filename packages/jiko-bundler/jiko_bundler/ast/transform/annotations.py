"""Postponed annotations: turn type expressions into strings."""

import ast
from typing import cast

from ...utils import stringify


class AnnotationsTransform(ast.NodeTransformer):
    """Preserve postponed annotations per module without a bundle-wide future flag."""

    def visit_arg(self, node: ast.arg) -> ast.arg:
        """Stringify a parameter annotation."""
        if node.annotation is not None:
            node.annotation = stringify(node.annotation)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        """Stringify a return annotation, then visit parameters and nested code."""
        if node.returns is not None:
            node.returns = stringify(node.returns)
        return cast(ast.FunctionDef, self.generic_visit(node))

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        """Stringify a coroutine return annotation, then visit its nested code."""
        if node.returns is not None:
            node.returns = stringify(node.returns)
        return cast(ast.AsyncFunctionDef, self.generic_visit(node))

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.AnnAssign:
        """Stringify variable annotations, leaving assigned values unchanged."""
        node.annotation = stringify(node.annotation)
        return cast(ast.AnnAssign, self.generic_visit(node))
