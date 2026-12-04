import os
import sys
from collections.abc import Callable
from contextlib import contextmanager

import c4d


class JbPoll(c4d.plugins.MessageData):
    """Runs a callback once a readiness check passes, then stops."""

    POLL_INTERVAL_MS = 1000
    MAX_POLLS = 60

    @classmethod
    def register(
        cls,
        message_id: int,
        callback: Callable[[], None],
        ready: Callable[[], bool],
        name: str = "Jiko Bridge Poll",
    ) -> bool:
        """Register a one-shot callback under the given message id."""
        return c4d.plugins.RegisterMessagePlugin(
            id=message_id,
            str=name,
            info=0,
            dat=cls(callback, ready),
        )

    def __init__(self, callback: Callable[[], None], ready: Callable[[], bool]):
        self._callback = callback
        self._ready = ready
        self._polls = 0
        self._pending = True

    def GetTimer(self) -> int:  # pylint: disable=invalid-name
        """Polling interval in milliseconds; zero stops the timer."""
        return self.POLL_INTERVAL_MS if self._pending else 0

    def CoreMessage(self, msg_id, _msg_data) -> bool:  # pylint: disable=invalid-name
        """Run the callback once the readiness check passes, then stop."""
        if not self._pending or msg_id != c4d.MSG_TIMER:
            return True

        self._polls += 1
        if self._ready():
            self._pending = False
            self._callback()
        elif self._polls >= self.MAX_POLLS:
            self._pending = False
        return True


def is_headless() -> bool:
    """Headless-режим: c4dpy или Cinema 4D Commandline."""
    executable = sys.argv[0].lower() if sys.argv else ""
    return "c4dpy" in executable


@contextmanager
def busy_cursor(status_text: str = ""):
    """Context manager to show a busy cursor with optional status text."""
    if status_text:
        c4d.StatusSetText(status_text)
    c4d.gui.SetMousePointer(c4d.MOUSE_BUSY)
    try:
        yield
    finally:
        c4d.gui.SetMousePointer(c4d.MOUSE_NORMAL)
        c4d.StatusClear()


def load_arnold_module():
    """Load Arnold module if it exists in the Cinema 4D library path."""
    try:
        arnold_folder = os.path.join(
            c4d.storage.GeGetC4DPath(c4d.C4D_PATH_LIBRARY), "scripts"
        )
        if os.path.exists(arnold_folder) and arnold_folder not in sys.path:
            sys.path.append(arnold_folder)
    except OSError as e:
        print(f"Failed to load Arnold module: {e}")
