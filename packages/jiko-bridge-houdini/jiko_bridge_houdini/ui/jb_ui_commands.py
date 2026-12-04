"""Viewport radial menu of the plugin."""

import hou
import radialmenu

from jiko_bridge_houdini.jb_commands import JbCommands
from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.ui.jb_ui_settings import JbUiSettings
from jiko_bridge_houdini.utils.jb_nodes import get_sublayer_node


class JbUiCommands:
    """Builds and installs the viewport radial menu of Jiko Bridge."""

    def install(self) -> None:
        """Hand the entries of the plugin to Houdini's radial menu."""
        radialmenu.setRadialMenu(self.entries())

    def entries(self) -> dict:
        """Describe the slots of the radial menu."""
        return {
            "n": {
                "type": "script_action",
                "label": "Import",
                "icon": "COMMON_file",
                "script": self.import_assets,
            },
            "e": {
                "type": "script_action",
                "label": "Solo",
                "icon": "BUTTONS_layer_solo",
                "script": self.solo,
            },
            "w": {
                "type": "script_action",
                "label": "Preview",
                "icon": "BUTTONS_render",
                "script": self.preview_asset,
            },
            "ne": {
                "type": "script_action",
                "label": "Select in Bridge",
                "icon": "BUTTONS_search",
                "script": self.select_asset,
            },
            "s": {
                "type": "script_action",
                "label": "Settings",
                "icon": "BUTTONS_gear",
                "script": self.open_settings,
            },
        }

    def import_assets(self, **_kwargs) -> None:
        """Import the assets of the selection, or the active asset of the bridge."""
        importer = JbCommands(get_sublayer_node()).asset_import
        if not hou.ui.displayConfirmation(importer.import_message()):
            return
        importer.import_assets()

    def solo(self, **_kwargs) -> None:
        """Isolate the assets of the selection, or release the ones already isolated."""
        JbCommands(get_sublayer_node()).asset_solo.solo()

    def preview_asset(self, **_kwargs) -> None:
        """Store the viewport capture as the preview of the selected asset."""
        preview = JbCommands(get_sublayer_node()).asset_preview
        if not hou.ui.displayConfirmation(preview.preview_message()):
            return
        preview.preview_asset()

    def select_asset(self, **_kwargs) -> None:
        """Select the assets of the scene selection in Jiko Bridge."""
        JbCommands(get_sublayer_node()).asset_select.select_asset()

    def open_settings(self, **_kwargs) -> None:
        """Show the settings dialog of the plugin."""
        if not hou.isUIAvailable():
            return
        JbUiSettings(JbSettings()).exec_()
