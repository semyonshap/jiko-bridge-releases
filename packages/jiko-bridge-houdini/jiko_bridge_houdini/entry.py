"""Entry point of the bundled plugin."""

from jiko_bridge_houdini.jb_commands import JbCommands
from jiko_bridge_houdini.utils.jb_hotkeys import install_hotkeys

__all__ = [
    "JbCommands",
    "install_hotkeys",
]
