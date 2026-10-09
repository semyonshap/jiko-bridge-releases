"""Hotkey bindings the plugin installs at startup."""

import hou

KEY = "Shift+J"

# Context and symbol of the radial menu the plugin puts its key on.
BINDINGS = (("h.pane.gview", "h.pane.gview.radial:jiko_bridge_viewport"),)


def install_hotkeys() -> None:
    """Bind the plugin's radial menus to their key in every pane that offers them."""
    for context, symbol in BINDINGS:
        if not _registered(context, symbol):
            continue
        hou.hotkeys.addAssignment(context, symbol, KEY)


def _registered(context: str, symbol: str) -> bool:
    """Whether Houdini has registered the given action in the given context."""
    return any(item["symbol"] == symbol for item in hou.hotkeys.commandsInContext(context))
