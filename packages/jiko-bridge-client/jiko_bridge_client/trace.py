"""Function-level tracing shared by every Jiko Bridge DCC plugin.

The plugin calls :func:`configure` once with the writer of its own console, so the
decorator and the base class stay in one place while the output stays DCC-specific.
"""

import functools
import inspect
import os
import time
from typing import Callable, Optional

TRACE = os.getenv("JB_TRACE", "").strip().lower() in ("1", "true", "yes", "on")

WRITER: list[Optional[Callable[[str], None]]] = [None]
DEPTH: list[int] = [0]


def configure(writer: Callable[[str], None]) -> None:
    """Set how a trace line reaches the console of the host application."""
    WRITER[0] = writer


def _emit(text: str) -> None:
    writer = WRITER[0]
    if writer is not None:
        try:
            writer(text)
            return
        except Exception:
            pass
    print(text)


def traced(func):
    """Log the entry, the exit and the exception of a call while ``JB_TRACE`` is on."""
    if not TRACE:
        return func

    name = func.__qualname__

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        pad = "  " * DEPTH[0]
        started = time.perf_counter()

        _emit(f"[JBTRACE] {pad}-> {name}")
        DEPTH[0] += 1
        try:
            result = func(*args, **kwargs)
        except BaseException as exc:
            DEPTH[0] -= 1
            _emit(f"[JBTRACE] {pad}!! {name} {type(exc).__name__}: {exc}")
            raise
        DEPTH[0] -= 1
        elapsed = (time.perf_counter() - started) * 1000.0
        _emit(f"[JBTRACE] {pad}<- {name} {elapsed:.1f}ms")
        return result

    return wrapper


class Traced:
    """Base class that traces every method its subclasses declare.

    Nothing is wrapped while ``JB_TRACE`` is off, so the cost is zero in release.
    Subclasses inherit the behaviour without naming the decorator anywhere.
    """

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if not TRACE:
            return

        for key, value in list(vars(cls).items()):
            if key.startswith("_"):
                continue
            if not inspect.isfunction(value):
                continue
            if hasattr(value, "__wrapped__"):
                continue
            setattr(cls, key, traced(value))
