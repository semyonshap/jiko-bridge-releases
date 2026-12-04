"""AST rewrite that pulls module-level imports out of a module body."""

import ast

from ..utils import is_import


class HoistTransform(ast.NodeTransformer):
    """Remove direct imports from a module body, leaving nested scope imports alone."""

    def __init__(self) -> None:
        self.statements: list[ast.Import | ast.ImportFrom] = []
        self.seen: set[tuple] = set()
        self.imports: list[ast.Import] = []
        self.aliases: dict[tuple[str, int], list[ast.alias]] = {}

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Keep only non-import statements; collected imports stay on the transformer."""
        node.body = [statement for statement in node.body if not self._take(statement)]
        return node

    @property
    def collected(self) -> list[ast.stmt]:
        """Module-level imports in emission order, 'import' statements first."""
        groups = {
            key: ast.ImportFrom(module=key[0] or None, names=names, level=key[1])
            for key, names in self.aliases.items()
        }
        return [*self.imports, *groups.values()]

    def _take(self, node: ast.stmt) -> bool:
        """Whether the statement is an import, recording one alias per statement."""
        if not is_import(node):
            return False
        self._collect(node)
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

    def _collect(self, node: ast.Import | ast.ImportFrom) -> None:
        """Group imports by module and drop aliases repeated across sections."""
        group_key = (node.module or "", node.level) if isinstance(node, ast.ImportFrom) else ("", 0)
        for alias in node.names:
            key = (type(node), *group_key, alias.name, alias.asname)
            if key in self.seen:
                continue
            self.seen.add(key)
            if isinstance(node, ast.Import):
                self.imports.append(ast.copy_location(ast.Import(names=[alias]), node))
                continue
            self.aliases.setdefault(group_key, []).append(alias)
