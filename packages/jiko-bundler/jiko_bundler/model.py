"""Data structures of the bundler: diagnostics, results and per-module metadata."""

import ast
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import NoReturn


class BundleError(ValueError):
    """An input cannot be safely represented as a flat source bundle."""


class BindingKind(str, Enum):
    """Origin of a name visible in the flat namespace."""

    DEFINITION = "definition"
    LOCAL = "local"
    EXTERNAL = "external"


@dataclass(frozen=True)
class Binding:
    """A name bound either by the module itself, a re-export, or a host import."""

    kind: BindingKind
    value: str

    @classmethod
    def definition(cls, module: str, symbol: str) -> "Binding":
        """A name the module defines itself."""
        return cls(BindingKind.DEFINITION, f"{module}:{symbol}")

    @classmethod
    def local(cls, module: str, symbol: str) -> "Binding":
        """A local symbol re-exported through an import."""
        return cls(BindingKind.LOCAL, f"{module}:{symbol}")

    @classmethod
    def external(cls, dotted: str) -> "Binding":
        """A host module or symbol kept external to the bundle."""
        return cls(BindingKind.EXTERNAL, dotted)

    @property
    def target(self) -> tuple[str, str]:
        """Module and symbol of a local re-export."""
        module, _, symbol = self.value.rpartition(":")
        return module, symbol


@dataclass(frozen=True)
class BundleResult:
    """Generated source and input files in dependency order, entry last."""

    source: str
    modules: tuple[Path, ...]


@dataclass
class Namespace:
    """Names a module contributes to, and observes in, the shared flat namespace."""

    bindings: dict[str, Binding] = field(default_factory=dict)
    aliases: dict[str, str] = field(default_factory=dict)
    shadowed: set[str] = field(default_factory=set)
    references: set[str] = field(default_factory=set)


@dataclass
class Module:
    """One parsed input file and the facts collected about it while bundling."""

    name: str
    path: Path
    tree: ast.Module
    dependencies: set[str] = field(default_factory=set)
    namespace: Namespace = field(default_factory=Namespace)
    typing_names: set[str] = field(default_factory=set)

    def fail(self, node: ast.AST, message: str) -> NoReturn:
        """Raise a diagnostic at the originating source location."""
        raise BundleError(f"{self.path}:{getattr(node, 'lineno', 1)}: {message}")
