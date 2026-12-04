"""Base transformer that dispatches scope-opening nodes to one rule."""

import ast

SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


class ScopeTransformer(ast.NodeTransformer):
    """Applies one header rewrite and one body rewrite to every scope-opening node."""

    def visit(self, node: ast.AST):
        """Run the hooks around the shared traversal of a scope node."""
        if not isinstance(node, SCOPES):
            return super().visit(node)
        self.before(node)
        self.generic_visit(node)
        return self.after(node)

    def before(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> None:
        """Rewrite the scope header before its body is visited."""

    def after(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        """Rewrite the scope node after its body is visited."""
        return node
