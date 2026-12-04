"""Conservative AST-based flattening into one shared Python namespace.

Inputs are parsed, never imported or executed. Unsupported module semantics
are errors rather than silently replaced by a runtime module loader.
"""

import os
from pathlib import Path
from typing import Iterable

from ..constants import ENTRY
from ..model import BundleError, BundleResult
from .analyzer import Analyzer
from .emitter import Emitter
from .source import Loader, Roots


class Bundler:
    """Runs the bundling pipeline over one entry file and writes the result."""

    def __init__(
        self,
        entry: str | Path,
        output: str | Path,
        *,
        search_paths: Iterable[str | Path] = (),
        ignore: Iterable[str] = (),
    ) -> None:
        self.entry = Path(entry).resolve()
        self.output = Path(output).resolve()
        self.roots = tuple(
            dict.fromkeys([Path(path).resolve() for path in search_paths] + [self.entry.parent])
        )
        self.ignore = tuple(ignore)
        for root in self.roots:
            if not root.is_dir():
                raise BundleError(f"Import root is not a directory: {root}")

    def run(self) -> BundleResult:
        """Load the entry, analyze and render the modules, then write the bundle."""
        roots = Roots(self.roots, self.ignore)
        modules = Loader(roots).load(ENTRY, self.entry)
        ordered, renames = Analyzer(modules).analyze()
        rendered = Emitter(modules, roots, renames).render(ordered, self.entry)
        result = BundleResult(rendered, tuple(module.path for module in ordered))
        self._write(result)
        return result

    def _write(self, result: BundleResult) -> None:
        """Atomically replace the output file, never overwriting an input module."""
        if self.output in result.modules:
            raise BundleError(f"Output would overwrite an input source: {self.output}")
        self.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.output.with_name(self.output.name + ".tmp")
        temporary.write_text(result.source, encoding="utf-8", newline="\n")
        os.replace(temporary, self.output)
