"""Viewport radial menu of the plugin."""

import hou
import jiko_bridge_houdini
import radialmenu


class JbUiCommands:
    """Builds and installs the viewport radial menu of Jiko Bridge."""

    def __init__(self) -> None:
        self.commands = jiko_bridge_houdini.JbCommands(hou.hipFile)

    def install(self) -> None:
        """Hand the entries of the plugin to Houdini's radial menu."""
        radialmenu.setRadialMenu(self.entries())

    def entries(self) -> dict:
        """Describe the slots of the radial menu."""
        return {
            "n": {
                "type": "script_action",
                "label": "Import",
                "script": self.import_assets,
            },
            "s": {
                "type": "script_action",
                "label": "Settings",
                "script": self.open_settings,
            },
        }

    def import_assets(self, **_kwargs) -> None:
        """Import the assets of the selection, or the active asset of the bridge."""
        importer = self.commands.asset_import
        if not hou.ui.displayConfirmation(importer.import_message()):
            return
        self.commands.import_assets()

    def open_settings(self, **_kwargs) -> None:
        """Show the settings dialog of the plugin."""
        jiko_bridge_houdini.show_settings()
