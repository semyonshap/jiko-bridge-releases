"""Stripping of docstrings from functions and classes."""

import ast

from ...utils import docstring


class DefinitionDocstringsTransform(ast.NodeTransformer):
    """Remove docstrings from functions and classes, keeping their bodies valid."""

    def _strip(self, node):
        self.generic_visit(node)
        if node.body and docstring(node.body[0]):
            node.body.pop(0)
        if not node.body:
            node.body.append(ast.Pass())
        return node

    visit_FunctionDef = _strip
    visit_AsyncFunctionDef = _strip
    visit_ClassDef = _strip
