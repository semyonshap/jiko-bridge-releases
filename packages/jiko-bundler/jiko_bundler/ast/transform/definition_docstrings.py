"""Stripping of docstrings from functions and classes."""

import ast

from ..utils import docstring
from .scope import ScopeTransformer


class DefinitionDocstringsTransform(ScopeTransformer):
    """Remove docstrings from functions and classes, keeping their bodies valid."""

    def after(self, node):
        """Remove a leading docstring and keep an empty body syntactically valid."""
        if node.body and docstring(node.body[0]):
            node.body.pop(0)
        if not node.body:
            node.body.append(ast.copy_location(ast.Pass(), node))
        return node
