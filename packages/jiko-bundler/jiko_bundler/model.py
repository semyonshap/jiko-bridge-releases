"""Data structures of the bundler: diagnostics, results and per-module metadata."""

import ast
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import NoReturn


class BundleError(ValueError):
    """An input cannot be safely represented as a flat source bundle."""


@dataclass(frozen=True, order=True)
class Symbol:
    """A named entity, identified by the module it belongs to and its own name."""

    module: str
    name: str


class BindingKind(str, Enum):
    """Origin of a name visible in the flat namespace."""

    DEFINITION = "definition"
    LOCAL = "local"
    EXTERNAL = "external"


@dataclass(frozen=True)
class Binding:
    """A name bound either by the module itself, a re-export, or a host import."""

    kind: BindingKind
    target: Symbol

    @classmethod
    def definition(cls, module: str, name: str) -> "Binding":
        """A name the module defines itself."""
        return cls(BindingKind.DEFINITION, Symbol(module, name))

    @classmethod
    def local(cls, module: str, name: str) -> "Binding":
        """A local symbol re-exported through an import."""
        return cls(BindingKind.LOCAL, Symbol(module, name))

    @classmethod
    def external(cls, dotted: str) -> "Binding":
        """A host module or symbol kept external to the bundle."""
        return cls(BindingKind.EXTERNAL, Symbol("", dotted))

    @property
    def is_definition(self) -> bool:
        """The name is defined by its own module."""
        return self.kind is BindingKind.DEFINITION

    @property
    def is_local(self) -> bool:
        """The name is a re-export that still has to be resolved."""
        return self.kind is BindingKind.LOCAL

    @property
    def is_external(self) -> bool:
        """The name belongs to the host program."""
        return self.kind is BindingKind.EXTERNAL


@dataclass(frozen=True)
class BundleResult:
    """Generated source and input files in dependency order, entry last."""

    source: str
    modules: tuple[Path, ...]


@dataclass
class Namespace:
    """Names a module contributes to, and observes in, the shared flat namespace."""

    bindings: dict[str, Binding] = field(default_factory=dict)
    module_aliases: dict[str, str] = field(default_factory=dict)
    alias_origins: dict[int, Symbol] = field(default_factory=dict)
    references: set[str] = field(default_factory=set)
    shadowed: set[str] = field(default_factory=set)
    type_only: set[str] = field(default_factory=set)

    def binding(self, name: str) -> Binding | None:
        """Binding of a name, or None when the module neither defines nor imports it."""
        return self.bindings.get(name)

    def definition(self, name: str) -> Symbol | None:
        """Symbol of a name this module defines itself."""
        binding = self.bindings.get(name)
        return binding.target if binding is not None and binding.is_definition else None

    def definitions(self) -> dict[str, Binding]:
        """Names this module defines itself, with their bindings."""
        return {name: binding for name, binding in self.bindings.items() if binding.is_definition}

    def alias_target(self, name: str) -> str | None:
        """Local module a name stands for, or None when it is not an alias."""
        return self.module_aliases.get(name)


@dataclass
class RenameMap:
    """Flat names chosen for definitions whose original name collided."""

    names: dict[Symbol, str] = field(default_factory=dict)

    def flat(self, target: Symbol) -> str:
        """Flat name of a definition, or its original name when it stayed unique."""
        return self.names.get(target, target.name)

    def flat_name(self, name: str, binding: Binding) -> str:
        """Name a binding gets in the flat namespace; only definitions can be renamed."""
        return self.names.get(binding.target, name) if binding.is_definition else name

    def record(self, target: Symbol, flat: str) -> None:
        """Store the flat name chosen for a colliding definition."""
        self.names[target] = flat


@dataclass
class Module:
    """One parsed input file and the facts collected about it while bundling."""

    name: str
    path: Path
    tree: ast.Module
    dependencies: set[str] = field(default_factory=set)
    namespace: Namespace = field(default_factory=Namespace)

    def fail(self, node: ast.AST, message: str) -> NoReturn:
        """Raise a diagnostic at the originating source location."""
        raise BundleError(f"{self.path}:{getattr(node, 'lineno', 1)}: {message}")
