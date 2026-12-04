"""Extraction of the module docstring before a code section is emitted."""

import ast
from typing import cast

from ...utils import docstring


class ModuleDocstringTransform(ast.NodeTransformer):
    """Pull the module docstring out of a body so it can become a comment."""

    def __init__(self) -> None:
        self.text: str | None = None

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Record the docstring and drop it from the emitted body."""
        if node.body and docstring(node.body[0]):
            statement = cast(ast.Expr, node.body.pop(0))
            self.text = cast(str, cast(ast.Constant, statement.value).value)
        return node
