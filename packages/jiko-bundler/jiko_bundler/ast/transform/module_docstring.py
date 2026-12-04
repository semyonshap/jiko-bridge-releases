"""Extraction of the module docstring before a code section is emitted."""

import ast


class ModuleDocstringTransform(ast.NodeTransformer):
    """Pull the module docstring out of a body so it can become a comment."""

    def __init__(self) -> None:
        self.text: str | None = None

    def visit_Module(self, node: ast.Module) -> ast.Module:
        """Record the docstring and drop it from the emitted body."""
        self.text = ast.get_docstring(node, clean=False)
        if self.text is not None:
            node.body = node.body[1:]
        return node
