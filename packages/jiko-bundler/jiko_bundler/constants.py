"""Constants shared by the bundling pipeline."""

# Synthetic name of the entry module inside the flat namespace.
ENTRY = "__entry__"

# File name of a regular package initializer.
PACKAGE_INIT = "__init__.py"

# Guard that holds typing-only imports.
TYPE_CHECKING = "TYPE_CHECKING"

# Module metadata a flat bundle cannot keep.
METADATA_NAMES = frozenset({"__all__", "__version__"})

# Names that only exist while the module is a real, importable module.
MODULE_IDENTITY = frozenset(
    {"__file__", "__path__", "__package__", "__spec__", "__loader__", "__cached__"}
)

# Calls that need a live interpreter namespace or a module registry.
DYNAMIC_CALLS = frozenset({"__import__", "exec", "eval", "globals", "locals"})
DYNAMIC_METHODS = frozenset({"import_module", "reload"})
DYNAMIC_EXTERNALS = frozenset(
    {f"builtins.{name}" for name in DYNAMIC_CALLS} | {"importlib.import_module", "importlib.reload"}
)
