"""AST rewrite that pulls module-level imports out of a module body."""

import ast

from ...utils import is_import


class HoistTransform(ast.NodeTransformer):
    """Remove direct imports from a module body, leaving nested scope imports alone."""

    def __init__(self) -> None:
        self.statements: list[ast.Import | ast.ImportFrom] = []

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Keep only non-import statements; collected imports stay on the transformer."""
        node.body = [statement for statement in node.body if not self._take(statement)]
        return node

    def _take(self, node: ast.stmt) -> bool:
        """Whether the statement is an import, recording one alias per statement."""
        if not is_import(node):
            return False
        if isinstance(node, ast.Import):
            self.statements.extend(
                ast.copy_location(ast.Import(names=[alias]), node) for alias in node.names
            )
        else:
            self.statements.append(
                ast.copy_location(
                    ast.ImportFrom(module=node.module, names=list(node.names), level=node.level),
                    node,
                )
            )
        return True
