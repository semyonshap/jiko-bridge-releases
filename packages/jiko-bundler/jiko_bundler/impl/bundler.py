"""Bundling implementation: read sources, resolve imports, analyse, emit."""

import ast
import textwrap
import tokenize
from pathlib import Path

from ..ast import (
    AnnotationsTransform,
    DefinitionDocstringsTransform,
    FlattenTransform,
    HoistTransform,
    InlineMainGuardsTransform,
    MetadataTransform,
    ModuleDocstringTransform,
    TypeCheckingTransform,
)
from ..ast.visitor.binding import BindingVisitor, nested_imports
from ..ast.visitor.forbidden import ForbiddenConstructs
from ..ast.visitor.graph import ModuleGraph
from ..constants import ENTRY, PACKAGE_INIT, TYPE_CHECKING
from ..model import BundleError, BundleResult, Module
from ..utils import docstring, is_import, make_module, mark_type_checking_imports

__all__ = ["Analysis", "Output", "Source"]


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
        mark_type_checking_imports(module.tree, TYPE_CHECKING)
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


class Analysis:
    """Rejects unsupported constructs and proves the shared namespace."""

    def __init__(self, modules: dict[str, Module]) -> None:
        self.modules = modules

    def run(self) -> None:
        """Collect bindings, reject forbidden constructs and validate collisions."""
        for module in self.modules.values():
            BindingVisitor(module).run()
            ForbiddenConstructs(module).visit(module.tree)
            self._reject_nested_imports(module)
        ModuleGraph(self.modules).validate()

    @staticmethod
    def _reject_nested_imports(module: Module) -> None:
        """Reject imports that sit inside a function, block or any nested scope."""
        for name in nested_imports(module):
            if name in module.type_checking_names:
                continue
            if name == "annotations" and module.future_annotations:
                continue
            if name in module.namespace.aliases:
                continue
            module.fail(module.tree, "Conditional module-level imports are unsupported.")


class Output:
    """Emits deterministic source from validated modules in dependency order."""

    def __init__(self, source: Source, strip_docstrings: bool) -> None:
        self.source = source
        self.strip_docstrings = strip_docstrings
        self.imports: list[ast.Import | ast.ImportFrom] = []
        self.seen: set[tuple] = set()
        self.groups: dict[tuple[str, int], ast.ImportFrom] = {}

    def build(self, ordered: list[Module], entry: Path) -> BundleResult:
        """Analyse the modules, then join their bodies into one source file."""
        Analysis(self.source.modules).run()
        chunks = ["# Generated by jiko-bundler. Edit the source files, not this bundle."]
        sections = [chunk for module in ordered for chunk in self._section(module, entry)]
        if self.imports:
            imports_module = make_module([statement for statement in self.imports])
            ast.fix_missing_locations(imports_module)
            sections.insert(0, ast.unparse(imports_module))
        rendered = "\n\n".join(chunks + sections) + "\n"
        try:
            compile(rendered, "<jiko-bundle>", "exec")
        except SyntaxError as error:
            raise BundleError(f"Invalid flattened source: {error}") from error
        return BundleResult(rendered, tuple(module.path for module in ordered))

    def _section(self, module: Module, entry: Path) -> list[str]:
        """Apply the emission rewrites to one module and render its body."""
        tree = make_module(module.tree.body)
        docstring_node = ModuleDocstringTransform()
        tree = docstring_node.visit(tree)
        tree = FlattenTransform(self.source.modules, module).visit(tree)
        tree = TypeCheckingTransform().visit(tree)
        if module.future_annotations:
            tree = AnnotationsTransform().visit(tree)
        if self.strip_docstrings:
            tree = DefinitionDocstringsTransform().visit(tree)
        hoist = HoistTransform()
        tree = hoist.visit(tree)
        self._hoist(hoist.statements)
        ast.fix_missing_locations(tree)
        label = module.name if module.name != ENTRY else entry.name
        chunks = [f"# --- {label} ---"]
        if docstring_node.text and not self.strip_docstrings:
            chunks.append(textwrap.indent(docstring_node.text, "# "))
        chunks.append(ast.unparse(tree))
        return chunks

    def _hoist(self, statements: list[ast.Import | ast.ImportFrom]) -> None:
        """Collect module imports, deduplicating aliases and grouping 'from' statements."""
        for node in statements:
            if isinstance(node, ast.ImportFrom):
                group_key = (node.module or "", node.level)
            else:
                group_key = ("", 0)
            for alias in node.names:
                key = (type(node), *group_key, getattr(alias, "name", ""), alias.asname)
                if key in self.seen:
                    continue
                self.seen.add(key)
                if isinstance(node, ast.Import):
                    self.imports.append(ast.Import(names=[alias]))
                    continue
                if group_key not in self.groups:
                    group = ast.ImportFrom(
                        module=group_key[0] or None, names=[], level=group_key[1]
                    )
                    self.groups[group_key] = group
                    self.imports.append(group)
                self.groups[group_key].names.append(alias)
