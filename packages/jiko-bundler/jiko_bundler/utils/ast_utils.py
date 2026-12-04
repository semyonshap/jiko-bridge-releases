"""Small AST predicates shared by the bundler steps."""

import ast
from typing import TypeGuard

# Attribute set on import nodes that live inside a 'if TYPE_CHECKING:' guard.
TYPE_CHECKING_FLAG = "_type_checking"


def main_guard(node: ast.AST) -> TypeGuard[ast.If]:
    """Whether the node is a top-level 'if __name__ == "__main__":' guard."""
    if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
        return False
    test = node.test
    if len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
        return False
    left, right = test.left, test.comparators[0]
    return any(
        isinstance(name, ast.Name)
        and name.id == "__name__"
        and isinstance(value, ast.Constant)
        and value.value == "__main__"
        for name, value in ((left, right), (right, left))
    )


def docstring(node: ast.AST) -> TypeGuard[ast.Expr]:
    """Whether the node is a bare string expression, i.e. a docstring."""
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def is_import(node: ast.AST) -> TypeGuard[ast.Import | ast.ImportFrom]:
    """Whether the node is any import statement."""
    return isinstance(node, (ast.Import, ast.ImportFrom))


def is_future_import(node: ast.AST) -> TypeGuard[ast.ImportFrom]:
    """Whether the node is 'from __future__ import ...'."""
    return isinstance(node, ast.ImportFrom) and node.module == "__future__"


def is_type_checking(node: ast.AST) -> TypeGuard[ast.Import | ast.ImportFrom]:
    """Whether the node is an import marked as typing-only."""
    if not isinstance(node, (ast.Import, ast.ImportFrom)):
        return False
    return bool(getattr(node, TYPE_CHECKING_FLAG, False))


def mark_type_checking(node: ast.AST) -> None:
    """Flag an import node as typing-only without a side table."""
    setattr(node, TYPE_CHECKING_FLAG, True)


def mark_type_checking_imports(tree: ast.Module, guard: str) -> None:
    """Flag every import inside a top-level 'if <guard>:' block."""
    for statement in guarded_imports(tree.body, guard):
        mark_type_checking(statement)


def make_module(body: list[ast.stmt]) -> ast.Module:
    """Wrap statements in a fresh module node."""
    return ast.Module(body=body, type_ignores=[])


def stringify(expr: ast.expr) -> ast.Constant:
    """Turn an annotation expression into its source-text constant."""
    return ast.copy_location(ast.Constant(value=ast.unparse(expr)), expr)


def is_guard(node: ast.AST, name: str) -> TypeGuard[ast.If]:
    """Whether the node is an 'if <name>:' block, possibly with a compound test."""
    return isinstance(node, ast.If) and any(
        isinstance(item, ast.Name) and item.id == name for item in ast.walk(node.test)
    )


def guard_blocks(body: list[ast.stmt], name: str) -> list[ast.If]:
    """Top-level 'if <name>:' blocks of a statement list."""
    return [node for node in body if is_guard(node, name)]


def guarded_imports(body: list[ast.stmt], name: str) -> list[ast.Import | ast.ImportFrom]:
    """Imports that sit directly inside a top-level 'if <name>:' block."""
    return [
        statement
        for block in guard_blocks(body, name)
        for statement in block.body
        if isinstance(statement, (ast.Import, ast.ImportFrom))
    ]


def bound_by_import(node: ast.Import | ast.ImportFrom) -> set[str]:
    """Names one import statement binds in its module."""
    if isinstance(node, ast.Import):
        return {alias.asname or alias.name.split(".")[0] for alias in node.names}
    return {alias.asname or alias.name for alias in node.names if alias.name != "*"}


def statements(node: ast.AST) -> list[ast.stmt]:
    """Statement list of a node, or an empty list when the node has none."""
    body = getattr(node, "body", None)
    return body if isinstance(body, list) else []


def docstring_ids(tree: ast.Module) -> set[int]:
    """Ids of the string constants that act as docstrings anywhere in the tree."""
    return {
        id(statement.value)
        for owner in ast.walk(tree)
        for statement in statements(owner)
        if docstring(statement)
    }
