"""Static re-export resolution to the original binding identity."""

from ..model import Binding, BindingKind, BundleError, Module


def identity(modules: dict[str, Module], module_name: str, name: str) -> Binding:
    """Follow static re-exports to the original binding identity."""
    visited: set[str] = set()
    while True:
        if module_name in visited:
            raise BundleError(f"Circular re-export: {module_name}.{name}")
        visited.add(module_name)
        module = modules[module_name]
        binding = module.namespace.bindings.get(name)
        if binding is None:
            raise BundleError(f"{module.path}: Imported symbol {name!r} is not statically defined.")
        if binding.kind is not BindingKind.LOCAL:
            return binding
        module_name, name = binding.target
