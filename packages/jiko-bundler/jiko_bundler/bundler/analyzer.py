"""Ordering and validation of loaded modules before rendering."""

from graphlib import CycleError, TopologicalSorter

from ..ast.utils import docstring, is_import
from ..ast.visitor.binding import BindingVisitor, nested_imports
from ..ast.visitor.forbidden import ForbiddenVisitor
from ..constants import ENTRY, PACKAGE_INIT
from ..model import Binding, BindingKind, BundleError, Module


class Analyzer:
    """Proves that the loaded modules can share one flat namespace."""

    def __init__(self, modules: dict[str, Module]) -> None:
        self.modules = modules

    def analyze(self) -> list[Module]:
        """Order the modules, collect bindings and reject unsupported constructs."""
        ordered = self._order()
        for module in ordered:
            BindingVisitor(module).run()
            ForbiddenVisitor(module).visit(module.tree)
            self._reject_nested_imports(module)
            self._reject_initializers(module)
        self._resolve_reexports()
        self._validate(ordered)
        return ordered

    def _resolve_reexports(self) -> None:
        """Rewrite every LOCAL binding to the definition or host import it points to."""
        for module in self.modules.values():
            for name in list(module.namespace.bindings):
                module.namespace.bindings[name] = self._identity(module.name, name)

    def _identity(self, module_name: str, name: str) -> Binding:
        """Follow a re-export chain until a non-local binding is reached."""
        seen: set[str] = set()
        while True:
            if module_name in seen:
                raise BundleError(f"Circular re-export: {module_name}.{name}")
            seen.add(module_name)
            module = self.modules[module_name]
            binding = module.namespace.bindings.get(name)
            if binding is None:
                raise BundleError(
                    f"{module.path}: Imported symbol {name!r} is not statically defined."
                )
            if binding.kind is not BindingKind.LOCAL:
                return binding
            module_name, name = binding.target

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

    def _validate(self, ordered: list[Module]) -> None:
        """Reject collisions and accidental capture in the shared namespace."""
        owners = self._owners(ordered)
        for module in ordered:
            namespace = module.namespace
            for name in namespace.references:
                if name not in namespace.bindings and name in owners:
                    raise BundleError(
                        f"{module.path}: Global {name!r} would accidentally bind to "
                        f"a symbol in {owners[name][1].path}."
                    )

    def _owners(self, ordered: list[Module]) -> dict[str, tuple[Binding, Module]]:
        """Map every global name to its defining module, rejecting collisions."""
        owners: dict[str, tuple[Binding, Module]] = {}
        for module in ordered:
            for name, origin in module.namespace.bindings.items():
                if name in owners and owners[name][0] != origin:
                    raise BundleError(
                        f"Global collision {name!r}: {owners[name][1].path} and {module.path}. "
                        "Rename the symbol or use a consistent import alias."
                    )
                owners[name] = (origin, module)
        return owners

    @staticmethod
    def _reject_nested_imports(module: Module) -> None:
        """Reject imports that sit inside a function, block or any nested scope."""
        for name in nested_imports(module):
            if name in module.typing_names:
                continue
            if name in module.namespace.aliases:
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
