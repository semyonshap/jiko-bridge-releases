"""Locating modules on disk and loading them into memory."""

from __future__ import annotations

import ast
import tokenize
from collections import deque
from pathlib import Path

from ..ast import ImportsTransform, InlineMainGuardsTransform, MetadataTransform
from ..constants import ENTRY, PACKAGE_INIT
from ..model import BundleError, Module


class Roots:
    """Configured import roots and the module names excluded from the bundle."""

    def __init__(self, roots, ignore) -> None:
        self.roots = tuple(Path(root).resolve() for root in roots)
        self.ignore = tuple(ignore)

    def is_ignored(self, name: str) -> bool:
        """Whether a module name is excluded from bundling, together with its submodules."""
        return any(name == item or name.startswith(item + ".") for item in self.ignore)

    def locate(self, name: str) -> Path | None:
        """Resolve a source module inside the roots; ignored names resolve to None."""
        if self.is_ignored(name):
            return None
        found = set(self._candidates(name))
        if len(found) > 1:
            choices = ", ".join(map(str, sorted(found)))
            raise BundleError(f"Ambiguous local module {name}: {choices}")
        return next(iter(found), None)

    def _candidates(self, name: str):
        """Yield the first matching file per root, packages before sibling modules."""
        for root in self.roots:
            stem = root.joinpath(*name.split("."))
            for candidate in (stem / PACKAGE_INIT, stem.with_suffix(".py")):
                if candidate.is_file():
                    yield candidate.resolve()
                    break

    def package_of(self, path: Path) -> str:
        """Dotted name of the package that holds the given source file."""
        for root in self.roots:
            try:
                relative = path.resolve().relative_to(root)
            except ValueError:
                continue
            parts = list(relative.with_suffix("").parts)
            if parts and parts[-1] == "__init__":
                parts.pop()
            return ".".join(parts)
        return ""


class Loader:
    """Parses sources reachable from an entry file and resolves their imports."""

    def __init__(self, roots: Roots) -> None:
        self.roots = roots
        self.modules: dict[str, Module] = {}
        self.paths: dict[Path, str] = {}
        self._pending: deque[str] = deque()

    def load(self, name: str, path: Path) -> dict[str, Module]:
        """Load the entry and every module its imports reach."""
        self.register(name, path)
        while self._pending:
            module = self.modules[self._pending.popleft()]
            ImportsTransform(self, module).resolve()
        return self.modules

    def register(self, name: str, path: Path) -> Module:
        """Parse a source once and queue it before its imports are analyzed."""
        if name in self.modules:
            return self.modules[name]
        if path in self.paths:
            existing = self.modules[self.paths[path]]
            # The entry file is also reachable through its own package name.
            if existing.name == name or ENTRY in (existing.name, name):
                return existing
            raise BundleError(f"Source has two module names: {existing.name}, {name}: {path}")
        module = self._parse(name, path)
        self.modules[name] = module
        self.paths[path] = name
        self._pending.append(name)
        return module

    @staticmethod
    def _parse(name: str, path: Path) -> Module:
        """Read a source file and apply the rewrites a freshly parsed module receives."""
        try:
            with tokenize.open(path) as stream:
                source = stream.read()
            if name == ENTRY and not source.strip():
                raise BundleError(f"Entry point is empty: {path}")
            tree = ast.parse(source, filename=str(path))
            compile(tree, str(path), "exec")
        except (SyntaxError, UnicodeError) as error:
            raise BundleError(f"{path}: {error}") from error
        if name != ENTRY:
            tree = InlineMainGuardsTransform().visit(tree)
            tree = MetadataTransform().visit(tree)
        return Module(name, path, tree)

    def load_with_parents(self, name: str, path: Path, importer: Module, node: ast.AST) -> Module:
        """Load a module together with its package initializers."""
        dependency = self.register(name, path)
        # Python executes package initializers even for 'from pkg.child import X'.
        parts = name.split(".")
        for index in range(1, len(parts)):
            parent = ".".join(parts[:index])
            parent_path = self.roots.locate(parent)
            if parent_path is None:
                importer.fail(node, f"Namespace packages are unsupported: {parent}")
            self.register(parent, parent_path)
        return dependency
