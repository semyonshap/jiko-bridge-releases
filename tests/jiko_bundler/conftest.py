"""Fixtures of the source bundler tests."""

from pathlib import Path

import pytest

from jiko_bundler.bundler import Builder

from .helpers import Bundle, write


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    """Directory of the module tree under test."""
    return tmp_path


@pytest.fixture
def bundle(tmp_path: Path) -> Bundle:
    """Write the given sources into a fresh tree and return the rendered bundle."""

    def build(files: dict[str, str], entry: str = "main.py") -> str:
        for name, text in files.items():
            write(tmp_path / name, text)
        result = Builder(tmp_path / entry, [tmp_path], [], False).build()
        compile(result.source, "<bundle>", "exec")
        return result.source

    return build
