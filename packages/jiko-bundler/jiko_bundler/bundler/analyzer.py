"""Ordering and validation of loaded modules before rendering."""

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter

from ..ast.utils import docstring, is_import
from ..ast.visitor.binding import BindingVisitor, nested_imports
from ..ast.visitor.forbidden import ForbiddenVisitor
from ..constants import ENTRY, PACKAGE_INIT
from ..model import Binding, BundleError, Module, RenameMap


class Analyzer:
    """Proves that the loaded modules can share one flat namespace."""

    def __init__(self, modules: dict[str, Module]) -> None:
        self.modules = modules

    def analyze(self) -> tuple[list[Module], RenameMap]:
        """Order the modules, collect bindings, rename collisions and validate."""
        ordered = self._order()
        for module in ordered:
            BindingVisitor(module).run()
            ForbiddenVisitor(module).visit(module.tree)
            self._reject_nested_imports(module)
            self._reject_initializers(module)
        self._resolve_reexports()
        renames = self._compute_renames(ordered)
        self._validate(ordered, renames)
        return ordered, renames

    def _resolve_reexports(self) -> None:
        """Rewrite every LOCAL binding to the definition or host import it points to."""
        for module in self.modules.values():
            for name in list(module.namespace.bindings):
                module.namespace.bindings[name] = self._identity(module.name, name)
            for key, origin in module.namespace.alias_origins.items():
                resolved = self._identity(origin.module, origin.name)
                module.namespace.alias_origins[key] = resolved.target

    def _identity(self, module_name: str, name: str) -> Binding:
        """Follow a re-export chain until a non-local binding is reached."""
        seen: set[str] = set()
        while True:
            if module_name in seen:
                raise BundleError(f"Circular re-export: {module_name}.{name}")
            seen.add(module_name)
            module = self.modules[module_name]
            binding = module.namespace.binding(name)
            if binding is None:
                raise BundleError(
                    f"{module.path}: Imported symbol {name!r} is not statically defined."
                )
            if not binding.is_local:
                return binding
            module_name, name = binding.target.module, binding.target.name

    def _compute_renames(self, ordered: list[Module]) -> RenameMap:
        """Prefix every colliding definition except the one the entry canonically names."""
        entry = ordered[-1]
        renames = RenameMap()
        taken = {name for module in ordered for name in module.namespace.bindings}
        groups: dict[str, dict[Binding, Module]] = defaultdict(dict)
        for module in ordered:
            for name, binding in module.namespace.definitions().items():
                groups[name].setdefault(binding, module)
        for symbol, origins in groups.items():
            if len(origins) <= 1:
                continue
            modules = list(origins.values())
            winner = self._canonical(entry, symbol, modules)
            for binding, module in origins.items():
                if module is winner:
                    continue
                target = binding.target
                prefix = target.module.replace(".", "_")
                candidate, counter = f"{prefix}_{target.name}", 0
                while candidate in taken:
                    counter += 1
                    candidate = f"{prefix}_{target.name}__{counter}"
                taken.add(candidate)
                renames.record(target, candidate)
        return renames

    @staticmethod
    def _canonical(entry: Module, symbol: str, modules: list[Module]) -> Module:
        """Pick the module whose definition keeps the plain name."""
        binding = entry.namespace.definition(symbol)
        if binding is not None:
            for module in modules:
                if module.name == binding.module:
                    return module
        # The entry may reach a definition through a module alias instead.
        for target in entry.namespace.module_aliases.values():
            for module in modules:
                if module.name == target or module.name.startswith(target + "."):
                    return module
        return min(modules, key=lambda module: module.name)

    def _order(self) -> list[Module]:
        """Topologically sort local dependencies, emitting the entry module last."""
        graph = {
            name: {item for item in module.dependencies if item in self.modules}
            for name, module in self.modules.items()
        }
        try:
            names = list(TopologicalSorter(graph).static_order())
        except CycleError as error:
            raise BundleError("Circular local imports: " + " -> ".join(error.args[1])) from error
        return sorted((self.modules[name] for name in names), key=lambda item: item.name == ENTRY)

    def _validate(self, ordered: list[Module], renames: RenameMap) -> None:
        """Reject collisions and accidental capture in the shared namespace."""
        owners = self._owners(ordered, renames)
        for module in ordered:
            namespace = module.namespace
            for name in namespace.references:
                if name in namespace.bindings or name in namespace.shadowed:
                    continue
                if name in namespace.type_only:
                    continue
                if name in owners:
                    raise BundleError(
                        f"{module.path}: Global {name!r} would accidentally bind to "
                        f"a symbol in {owners[name][1].path}."
                    )

    def _owners(
        self, ordered: list[Module], renames: RenameMap
    ) -> dict[str, tuple[Binding, Module]]:
        """Map every flat name to its defining module, rejecting real collisions."""
        owners: dict[str, tuple[Binding, Module]] = {}
        for module in ordered:
            for name, binding in module.namespace.bindings.items():
                flat = renames.flat_name(name, binding)
                if flat in owners and owners[flat][0] != binding:
                    raise BundleError(
                        f"Global collision {flat!r}: {owners[flat][1].path} and {module.path}. "
                        "Rename the symbol or use a consistent import alias."
                    )
                owners[flat] = (binding, module)
        return owners

    @staticmethod
    def _reject_nested_imports(module: Module) -> None:
        """Reject imports that sit inside a function, block or any nested scope."""
        for name in nested_imports(module):
            if name in module.namespace.type_only:
                continue
            if name in module.namespace.module_aliases:
                continue
            module.fail(module.tree, "Conditional module-level imports are unsupported.")

    @staticmethod
    def _reject_initializers(module: Module) -> None:
        """Reject package initializers that execute code when the package is imported."""
        if module.name == ENTRY or module.path.name != PACKAGE_INIT:
            return
        for statement in module.tree.body:
            if docstring(statement) or is_import(statement):
                continue
            module.fail(
                statement,
                "Implicit package initializers must contain only imports and docstrings. "
                "Move initialization into an explicit function.",
            )
