"""Inlining of module '__main__' guards so imported scripts do not run them."""

import ast

from ..utils import is_main_guard


class InlineMainGuardsTransform(ast.NodeTransformer):
    """Inline 'if __name__ == "__main__":' branches so imported scripts do not run them."""

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Replace each top-level main guard with its else-branch."""
        body: list[ast.stmt] = []
        for statement in node.body:
            body.extend(statement.orelse if is_main_guard(statement) else [statement])
        node.body = body
        result = self.generic_visit(node)
        assert isinstance(result, ast.Module)
        return result
