"""Postponed annotations: turn type expressions into strings."""

import ast

from ..utils import stringify
from .scope import ScopeTransformer


class AnnotationsTransform(ScopeTransformer):
    """Preserve postponed annotations per module without a bundle-wide future flag."""

    def before(self, node) -> None:
        """Stringify the return annotation of a function or coroutine."""
        returns = getattr(node, "returns", None)
        if returns is not None:
            node.returns = stringify(returns)

    def visit_arg(self, node: ast.arg) -> ast.arg:
        """Stringify a parameter annotation."""
        if node.annotation is not None:
            node.annotation = stringify(node.annotation)
        return node

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.AnnAssign:
        """Stringify variable annotations, leaving assigned values unchanged."""
        node.annotation = stringify(node.annotation)
        self.generic_visit(node)
        return node
