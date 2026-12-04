"""Locating, parsing and registering every module reachable from an entry file."""

import ast
import tokenize
from pathlib import Path

from ..ast import InlineMainGuardsTransform, MetadataTransform
from ..constants import ENTRY, PACKAGE_INIT
from ..model import BundleError, Module
from ..utils import docstring, is_import


class Source:
    """Locates, parses and registers every module reachable from one entry file."""

    def __init__(self, roots, external) -> None:
        self.roots = tuple(roots)
        self.external = tuple(external)
        self.modules: dict[str, Module] = {}
        self.paths: dict[Path, str] = {}

    def is_external(self, name: str) -> bool:
        """Whether a module name is excluded from bundling, together with its submodules."""
        return any(name == item or name.startswith(item + ".") for item in self.external)

    def locate(self, name: str) -> Path | None:
        """Resolve a source module inside the configured roots; external names resolve to None."""
        if self.is_external(name):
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

    def load(self, name: str, path: Path) -> Module:
        """Parse a source once and register it before its imports are analyzed."""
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
        """Load a module and validate its declarative package initializers."""
        dependency = self.load(name, path)
        # Python executes package initializers even for 'from pkg.child import X'.
        # Declarative initializers can be included without partial-module execution.
        parts = name.split(".")
        for index in range(1, len(parts)):
            parent = ".".join(parts[:index])
            parent_path = self.locate(parent)
            if parent_path is None:
                importer.fail(node, f"Namespace packages are unsupported: {parent}")
            parent_module = self.load(parent, parent_path)
            if parent_module.name == ENTRY or parent_module.path.name != PACKAGE_INIT:
                continue
            for statement in parent_module.tree.body:
                if not (docstring(statement) or is_import(statement)):
                    parent_module.fail(
                        statement,
                        "Implicit package initializers must contain only imports and docstrings. "
                        "Move initialization into an explicit function.",
                    )
        return dependency
