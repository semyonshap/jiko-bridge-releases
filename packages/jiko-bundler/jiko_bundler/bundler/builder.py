"""Conservative AST-based flattening into one shared Python namespace.

Inputs are parsed, never imported or executed. Unsupported module semantics
are errors rather than silently replaced by a runtime module loader.
"""

import os
from pathlib import Path
from typing import Iterable

from ..ast import resolve_all
from ..constants import ENTRY
from ..model import BundleError, BundleResult
from .output import Output
from .source import Source


class Builder:
    """Runs the bundling pipeline over one entry file."""

    def __init__(
        self,
        entry: str | Path,
        search_paths: Iterable[str | Path],
        external: Iterable[str],
        strip_docstrings: bool,
    ) -> None:
        self.entry = Path(entry).resolve()
        self.roots = tuple(
            dict.fromkeys([Path(path).resolve() for path in search_paths] + [self.entry.parent])
        )
        for root in self.roots:
            if not root.is_dir():
                raise BundleError(f"Import root is not a directory: {root}")
        self.external = tuple(external)
        self.strip_docstrings = strip_docstrings

    def build(self) -> BundleResult:
        """Load the entry, resolve imports, validate the graph and render the bundle."""
        source = Source(self.roots, self.external)
        source.load(ENTRY, self.entry)
        resolve_all(source)
        return Output(source, self.strip_docstrings).build(
            list(source.modules.values()), self.entry
        )


def bundle(
    entry: str | Path,
    *,
    search_paths: Iterable[str | Path] = (),
    external: Iterable[str] = (),
    strip_docstrings: bool = False,
) -> BundleResult:
    """Bundle an entry script and local static imports without executing inputs.

    Only explicit import roots and the entry's directory are searched. Imports
    not found there remain external. See README for the supported Python subset.
    """
    return Builder(entry, search_paths, external, strip_docstrings).build()


def bundle_to_file(
    entry: str | Path,
    output: str | Path,
    *,
    search_paths: Iterable[str | Path] = (),
    external: Iterable[str] = (),
    strip_docstrings: bool = False,
) -> BundleResult:
    """Bundle an entry script and atomically replace the output file.

    Only explicit import roots and the entry's directory are searched. Imports
    not found there remain external, and no input module is ever overwritten.
    """
    result = Builder(entry, search_paths, external, strip_docstrings).build()
    destination = Path(output).resolve()
    if destination in result.modules:
        raise BundleError(f"Output would overwrite an input source: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(result.source, encoding="utf-8", newline="\n")
    os.replace(temporary, destination)
    return result
