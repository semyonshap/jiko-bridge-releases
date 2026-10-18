"""Keyboard shortcuts the plugin installs at startup."""

import hou

KEY = "Shift+J"

# Context and symbol of the radial menu the plugin puts its key on.
BINDINGS = (("h.pane.gview", "h.pane.gview.radial:jiko_bridge_viewport"),)


def register_shortcuts() -> None:
    """Bind the plugin's radial menus to their key in every pane that offers them."""
    for context, symbol in BINDINGS:
        commands = hou.hotkeys.commandsInContext(context)
        if any(item["symbol"] == symbol for item in commands):
            hou.hotkeys.addAssignment(context, symbol, KEY)
