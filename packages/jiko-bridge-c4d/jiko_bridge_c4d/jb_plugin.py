import c4d
from jiko_bridge_c4d.jb_shortcuts import register_shortcuts
from jiko_bridge_c4d.jb_utils import JbPoll
from jiko_bridge_c4d.ui.jb_ui_commands import JbUiCommands

JIKO_BRIDGE_ID = 1096086
JIKO_BRIDGE_SHORTCUT_ID = 1096088
JIKO_BRIDGE_NAME = "Jiko Bridge"
JIKO_BRIDGE_HELP = "Jiko Bridge help to improve your workflow"


class JikoBridge(c4d.plugins.CommandData):
    """Main command plugin class for Jiko Bridge."""

    def GetScriptName(self):  # pylint: disable=invalid-name
        """Return a stable script name."""
        return JIKO_BRIDGE_NAME

    def Execute(self, doc):  # pylint: disable=invalid-name
        """Show the Jiko Bridge commands popup menu."""
        JbUiCommands(doc).show_popup_menu()
        return True


def registerJikoBridge() -> None:  # pylint: disable=invalid-name
    """Register the stable command plugin once in Cinema 4D.

    Called once by the ``jiko_bridge_c4d.pyp`` entry point on plugin load.
    """
    if not c4d.plugins.FindPlugin(JIKO_BRIDGE_ID, c4d.PLUGINTYPE_COMMAND):
        try:
            c4d.plugins.RegisterCommandPlugin(
                id=JIKO_BRIDGE_ID,
                str=JIKO_BRIDGE_NAME,
                info=0,
                help=JIKO_BRIDGE_HELP,
                dat=JikoBridge(),
                icon=None,
            )
        except (TypeError, RuntimeError, ValueError) as e:
            print(f"Failed to register Jiko Bridge plugin: {e}")
            return

    JbPoll.register(
        JIKO_BRIDGE_SHORTCUT_ID,
        lambda: register_shortcuts(JIKO_BRIDGE_ID),
        lambda: (c4d.documents.GetActiveDocument() is not None and c4d.gui.GetShortcutCount() > 0),
        name="Jiko Bridge Shortcuts",
    )
