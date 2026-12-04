"""Renaming of a module's own definitions to their flat bundle names."""

import ast
import re

from ...model import Module, RenameMap
from .scope import ScopeTransformer


class RenameTransform(ScopeTransformer):
    """Rewrites the definitions chosen by the analyzer, and every reference to them."""

    def __init__(self, module: Module, renames: RenameMap) -> None:
        self.module = module
        self.renames = renames
        names = sorted(self._renamed_names(), key=len, reverse=True)
        self._annotations = re.compile(r"\b(?:" + "|".join(names) + r")\b") if names else None

    def _renamed_names(self) -> list[str]:
        """Escaped names of this module that annotations may mention and got renamed."""
        names = {name for name in self.module.namespace.bindings if self._flat(name) != name}
        names |= {
            target.name
            for target in self.renames.names
            if target.module == self.module.name or target.module in self.module.dependencies
        }
        return [re.escape(name) for name in names]

    def _flat(self, name: str) -> str:
        """Flat name of a module-level name, or the name itself when it stays plain."""
        binding = self.module.namespace.binding(name)
        return name if binding is None else self.renames.flat_name(name, binding)

    def visit_Name(self, node: ast.Name) -> ast.Name:
        """Rename a reference to a module-level definition that got a flat name."""
        target = self.module.namespace.alias_origins.get(id(node))
        if target is not None:
            node.id = self.renames.flat(target)
            return node
        node.id = self._flat(node.id)
        return node

    def before(self, node) -> None:
        """Rename the definition and the names inside its annotations."""
        node.name = self._flat(node.name)
        self._annotation(getattr(node, "returns", None))

    def visit_arg(self, node: ast.arg) -> ast.arg:
        """Rename names inside a parameter annotation."""
        self._annotation(node.annotation)
        self.generic_visit(node)
        return node

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.AnnAssign:
        """Rename names inside a variable annotation."""
        self._annotation(node.annotation)
        self.generic_visit(node)
        return node

    def _annotation(self, node: ast.expr | None) -> None:
        """Rename renamed names inside a stringified annotation expression."""
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            return
        if not isinstance(self._annotations, re.Pattern):
            return
        node.value = self._annotations.sub(lambda match: self._flat(match.group(0)), node.value)
