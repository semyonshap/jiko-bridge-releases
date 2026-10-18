"""Entry point of the bundled plugin."""

from jiko_bridge_houdini.jb_commands import JbCommands
from jiko_bridge_houdini.jb_shortcuts import register_shortcuts

__all__ = [
    "JbCommands",
    "register_shortcuts",
]
