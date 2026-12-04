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
        Bundler(sources / "main.py", sources / "bundle.py", search_paths=[sources], ignore=[]).run()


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


def test_colliding_definitions_are_prefixed(bundle: Bundle) -> None:
    """Two modules defining one name must both survive, the entry keeping it plain."""
    source = bundle(
        {
            "pkg_a.py": "class Scene:\n    origin = 'a'\n",
            "pkg_b.py": "class Scene:\n    origin = 'b'\n",
            "main.py": "import pkg_a\nimport pkg_b\nassert pkg_a.Scene().origin == 'a'\n",
        }
    )
    assert "class Scene:" in source
    assert "class pkg_b_Scene:" in source
    exec(source, {})  # pylint: disable=exec-used


def test_collision_winner_is_driven_by_the_entry(bundle: Bundle) -> None:
    """The definition the entry references keeps its plain name."""
    source = bundle(
        {
            "pkg_a.py": "class Scene:\n    origin = 'a'\n",
            "pkg_b.py": "import pkg_a\nclass Scene:\n    origin = 'b'\n",
            "main.py": "import pkg_b\nassert pkg_b.Scene().origin == 'b'\n",
        }
    )
    assert "class pkg_a_Scene:" in source
    assert "class Scene:" in source


def test_shadowing_a_definition_is_rejected(sources: Path) -> None:
    """A local name must not shadow a module-level definition that can be renamed."""
    write(sources / "main.py", "class Scene:\n    pass\ndef foo(Scene):\n    return Scene\n")
    with pytest.raises(BundleError, match="shadowed"):
        Bundler(sources / "main.py", sources / "bundle.py", search_paths=[sources], ignore=[]).run()


def test_local_names_of_colliding_modules_are_untouched(bundle: Bundle) -> None:
    """A local parameter must not be rebound to another module's renamed definition."""
    source = bundle(
        {
            "pkg_a.py": "class Scene:\n    origin = 'a'\n",
            "pkg_b.py": "class Scene:\n    origin = 'b'\n",
            "main.py": (
                "import pkg_a\nimport pkg_b\n"
                "def foo(Scene):\n    return Scene\n"
                "assert foo(1) == 1\n"
            ),
        }
    )
    exec(source, {})  # pylint: disable=exec-used
    assert "def foo(Scene):" in source


def test_runtime_strings_are_not_renamed(bundle: Bundle) -> None:
    """Plain string values keep their text even when a definition shares the name."""
    source = bundle(
        {
            "pkg_a.py": "class Scene:\n    origin = 'a'\n",
            "pkg_b.py": "class Scene:\n    origin = 'b'\n",
            "main.py": "import pkg_a\nimport pkg_b\nlabel = 'Scene'\nassert label == 'Scene'\n",
        }
    )
    exec(source, {})  # pylint: disable=exec-used
    assert "label = 'Scene'" in source


def test_output_never_overwrites_an_input(sources: Path) -> None:
    """Writing over a bundled source must be rejected."""
    write(sources / "mod.py", "VALUE = 1\n")
    write(sources / "main.py", "import mod\n")
    with pytest.raises(BundleError, match="overwrite"):
        Bundler(sources / "main.py", sources / "mod.py", search_paths=[sources], ignore=[]).run()
