"""Flattening of module.symbol accesses into plain symbol names."""

import ast

from ...constants import ENTRY


class FlattenTransform(ast.NodeTransformer):
    """Replace static module.symbol access with the symbol's flat name."""

    def __init__(self, modules, module):
        self.modules = modules
        self.module = module

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        """Resolve the longest known module prefix before visiting its root name."""
        namespace = self.module.namespace
        parts: list[str] = []
        root: ast.expr = node
        while isinstance(root, ast.Attribute):
            parts.insert(0, root.attr)
            root = root.value
        if not isinstance(root, ast.Name) or root.id not in namespace.aliases:
            return self.generic_visit(node)
        target = namespace.aliases[root.id]
        while parts and target + "." + parts[0] in self.modules:
            target += "." + parts.pop(0)
        if not parts or target not in self.modules:
            self.module.fail(node, "Local module objects cannot be used as runtime values.")
        if not isinstance(node.ctx, ast.Load):
            self.module.fail(node, "Assignment through a local module alias is unsupported.")
        symbol = parts.pop(0)
        if symbol not in self.modules[target].namespace.bindings:
            self.module.fail(node, f"Imported symbol {symbol!r} is not statically defined.")
        if symbol in namespace.shadowed:
            self.module.fail(node, f"Flattened symbol {symbol!r} would capture a local binding.")
        replacement: ast.expr = ast.copy_location(ast.Name(id=symbol, ctx=ast.Load()), node)
        for attribute in parts:
            replacement = ast.copy_location(
                ast.Attribute(value=replacement, attr=attribute, ctx=ast.Load()), node
            )
        return replacement

    def visit_Name(self, node) -> ast.AST:
        """Module aliases may only occur as the root of an attribute access."""
        if node.id in self.module.namespace.aliases:
            self.module.fail(node, "Local module objects cannot be passed around or inspected.")
        if node.id == "__name__" and self.module.name != ENTRY:
            return ast.copy_location(ast.Constant(value=self.module.name), node)
        return node
