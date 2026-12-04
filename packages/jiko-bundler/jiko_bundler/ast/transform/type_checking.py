"""Removal of typing-only 'if TYPE_CHECKING:' guards."""

import ast

from ...constants import TYPE_CHECKING
from ...utils import is_guard


class TypeCheckingTransform(ast.NodeTransformer):
    """Drop 'if TYPE_CHECKING:' blocks: their imports belong to typing only."""

    def visit_If(self, node: ast.If) -> ast.AST | list[ast.stmt]:
        """Remove the guard together with its typing-only imports."""
        if is_guard(node, TYPE_CHECKING):
            return []
        return self.generic_visit(node)
