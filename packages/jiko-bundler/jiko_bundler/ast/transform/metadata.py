"""Removal of module metadata that a flat bundle cannot keep."""

import ast

from ...constants import METADATA_NAMES


class MetadataTransform(ast.NodeTransformer):
    """Drop literal, unread __all__/__version__ assignments."""

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Remove metadata assignments that nothing in the module reads."""
        reads = {
            item.id
            for item in ast.walk(node)
            if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Load)
        }
        node.body = [
            statement for statement in node.body if not self._is_unread_metadata(statement, reads)
        ]
        return node

    @staticmethod
    def _is_unread_metadata(node: ast.stmt, reads: set[str]) -> bool:
        """Whether the statement is a literal, unread export list or package version."""
        if not (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in METADATA_NAMES - reads
        ):
            return False
        try:
            ast.literal_eval(node.value)
        except (ValueError, TypeError):
            return False
        return True
