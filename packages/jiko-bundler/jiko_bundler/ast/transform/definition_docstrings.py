"""Stripping of docstrings from functions and classes."""

import ast
from typing import cast

from ...utils import docstring


class DefinitionDocstringsTransform(ast.NodeTransformer):
    """Remove docstrings from functions and classes, keeping their bodies valid."""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        """Strip the docstring of a function definition."""
        return cast(ast.FunctionDef, self._strip(node))

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        """Strip the docstring of a coroutine definition."""
        return cast(ast.AsyncFunctionDef, self._strip(node))

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        """Strip the docstring of a class definition."""
        return cast(ast.ClassDef, self._strip(node))

    def _strip(self, node):
        """Remove a leading docstring and keep an empty body syntactically valid."""
        self.generic_visit(node)
        if node.body and docstring(node.body[0]):
            node.body.pop(0)
        if not node.body:
            node.body.append(ast.copy_location(ast.Pass(), node))
        return node
