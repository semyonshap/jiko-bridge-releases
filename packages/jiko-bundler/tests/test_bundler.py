"""Regression tests for the source bundler."""

from pathlib import Path

import pytest

from jiko_bundler.bundler import Bundler
from jiko_bundler.model import BundleError

from .helpers import Bundle, write


def test_future_annotations_stringify_parameters(bundle: Bundle) -> None:
    """A forward reference must survive flattening when annotations are postponed."""
    source = bundle(
        {
            "m.py": (
                "from __future__ import annotations\n"
                "def f(x: Later) -> Later:\n"
                "    return x\n"
                "class Later:\n"
                "    pass\n"
            ),
            "main.py": "import m\n",
        }
    )
    assert "def f(x: 'Later') -> 'Later':" in source


def test_future_annotations_do_not_disable_conditional_import_check(sources: Path) -> None:
    """Postponed annotations must not whitelist unrelated conditional imports."""
    write(sources / "m.py", "from __future__ import annotations\nif True:\n    import os\n")
    write(sources / "main.py", "import m\n")
    with pytest.raises(BundleError, match="Conditional module-level imports"):
        Bundler(
            sources / "main.py", sources / "bundle.py", search_paths=[sources], external=[]
        ).run()


def test_aliased_submodule_import_is_flattened(bundle: Bundle) -> None:
    """`from pkg import mod as m` must bind the alias instead of the module name."""
    source = bundle(
        {
            "pkg/__init__.py": "from .mod import VALUE\n",
            "pkg/mod.py": "VALUE = 42\n",
            "main.py": "from pkg import mod as m\nprint(m.VALUE)\n",
        }
    )
    assert "m = mod" not in source
    exec(source, {})  # pylint: disable=exec-used


def test_output_never_overwrites_an_input(sources: Path) -> None:
    """Writing over a bundled source must be rejected."""
    write(sources / "mod.py", "VALUE = 1\n")
    write(sources / "main.py", "import mod\n")
    with pytest.raises(BundleError, match="overwrite"):
        Bundler(sources / "main.py", sources / "mod.py", search_paths=[sources], external=[]).run()
