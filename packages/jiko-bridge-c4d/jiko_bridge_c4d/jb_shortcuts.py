"""Keyboard shortcuts the plugin installs at startup."""

import c4d

QUALIFIERS = {"SHIFT": 1, "CTRL": 2, "ALT": 4}


def register_shortcuts(
    plugin_id: int, key: int = ord("J"), qualifiers: int = QUALIFIERS["SHIFT"]
) -> None:
    """Assign the plugin shortcut once, so an existing user binding stays untouched."""
    for index in range(c4d.gui.GetShortcutCount()):
        if c4d.gui.GetShortcut(index)[c4d.SHORTCUT_PLUGINID] == plugin_id:
            return

    bc = c4d.BaseContainer()
    bc[0] = qualifiers
    bc[1] = key
    bc[c4d.SHORTCUT_PLUGINID] = plugin_id
    bc[c4d.SHORTCUT_ADDRESS] = 0
    bc[c4d.SHORTCUT_OPTIONMODE] = 0
    c4d.gui.AddShortcut(bc)
