"""Dependency ordering and shared-namespace validation across modules."""

from graphlib import CycleError, TopologicalSorter

from ...constants import ENTRY
from ...model import Binding, BundleError, Module
from ...utils import identity as resolve_identity


class ModuleGraph:
    """Sorts modules and proves the shared namespace has no collisions."""

    def __init__(self, modules: dict[str, Module]) -> None:
        self.modules = modules

    def order(self) -> list[Module]:
        """Topologically sort dependencies, reporting the full cycle on failure."""
        graph = {
            name: {item for item in module.dependencies if item in self.modules}
            for name, module in self.modules.items()
        }
        sorter = TopologicalSorter(graph)
        try:
            names = list(sorter.static_order())
        except CycleError as error:
            raise BundleError("Circular local imports: " + " -> ".join(error.args[1])) from error
        # The entry is the flat module itself, so it must be emitted last.
        return sorted(
            (self.modules[name] for name in names),
            key=lambda module: module.name == ENTRY,
        )

    def validate(self) -> None:
        """Reject collisions and accidental capture in the shared namespace."""
        ordered = self.order()
        owners: dict[str, tuple[Binding, Module]] = {}
        for module in ordered:
            for name in module.namespace.bindings:
                origin = resolve_identity(self.modules, module.name, name)
                if name in owners and owners[name][0] != origin:
                    raise BundleError(
                        f"Global collision {name!r}: {owners[name][1].path} and {module.path}. "
                        "Rename the symbol or use a consistent import alias."
                    )
                owners[name] = (origin, module)

        for module in ordered:
            namespace = module.namespace
            for name in namespace.references:
                if name not in namespace.bindings and name in owners:
                    raise BundleError(
                        f"{module.path}: Global {name!r} would accidentally bind to "
                        f"a symbol in {owners[name][1].path}."
                    )
