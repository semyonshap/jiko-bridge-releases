"""Keyboard shortcuts the plugin installs at startup."""

import c4d


def register_shortcuts(plugin_id: int) -> None:
    """Assign Shift+J to the plugin, unless it already has it."""
    qualifiers = c4d.QUALIFIER_SHIFT
    key = ord("J")

    count = c4d.gui.GetShortcutCount()
    if count == 0:
        return

    for index in range(count):
        shortcut = c4d.gui.GetShortcut(index)
        if shortcut.GetInt32(c4d.SHORTCUT_PLUGINID, -1) != plugin_id:
            continue
        if shortcut[0] == qualifiers and shortcut[1] == key:
            return

    bc = c4d.BaseContainer()
    bc[0] = qualifiers
    bc[1] = key
    bc[c4d.SHORTCUT_PLUGINID] = plugin_id
    bc[c4d.SHORTCUT_ADDRESS] = 0
    bc[c4d.SHORTCUT_OPTIONMODE] = 0
    c4d.gui.AddShortcut(bc)
