"""Helpers of the source bundler tests."""

from pathlib import Path
from typing import Protocol


class Bundle(Protocol):
    """Renders a bundle from a mapping of file names to sources."""

    def __call__(self, files: dict[str, str], entry: str = "main.py") -> str: ...


def write(path: Path, text: str) -> Path:
    """Create a source file, making parent directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
