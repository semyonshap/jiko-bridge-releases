"""Popup menu of the Cinema 4D plugin, with one entry per command."""

import c4d
from jiko_bridge_c4d.jb_commands import (
    JbAssetExporter,
    JbAssetImporter,
    JbAssetInstance,
    JbAssetPreview,
    JbAssetSelect,
    JbAssetSolo,
)
from jiko_bridge_c4d.jb_types import JbSource
from jiko_bridge_c4d.ui.jb_ui_settings import JbUiSettings

IDC_POPUP_ACTION_IMPORT = 2001
IDC_POPUP_ACTION_EXPORT = 2002
IDC_POPUP_ACTION_SOLO = 2003
IDC_POPUP_ACTION_INSTANCE = 2004
IDC_POPUP_ACTION_SETTINGS = 2005
IDC_POPUP_ACTION_SELECT = 2006
IDC_POPUP_ACTION_PREVIEW = 2007


class JbUiCommands:
    """Popup menu of the plugin, with one entry per command."""

    def __init__(self, source: JbSource):
        self.doc = source
        self.asset_import = JbAssetImporter(source)
        self.asset_export = JbAssetExporter(source)
        self.asset_instance = JbAssetInstance(source)
        self.asset_select = JbAssetSelect(source)
        self.asset_preview = JbAssetPreview(source)
        self.asset_solo = JbAssetSolo(source)
        self._settings_dialog = JbUiSettings(source)

    def export_asset(self):
        """Export asset to Jiko Bridge."""
        self.doc.StartUndo()
        try:
            msg = self.asset_export.export_message()
            if c4d.gui.QuestionDialog(msg):
                self.asset_export.export_asset()
        finally:
            self.doc.EndUndo()
            c4d.EventAdd()

    def import_asset(self):
        """Import asset from Jiko Bridge."""
        self.doc.StartUndo()
        try:
            msg = self.asset_import.import_message()
            if c4d.gui.QuestionDialog(msg):
                self.asset_import.import_assets()
        finally:
            self.doc.EndUndo()
            c4d.EventAdd()

    def instance_asset(self):
        """Instance the active asset from Jiko Bridge."""
        self.doc.StartUndo()
        try:
            msg = self.asset_instance.instance_message()
            if c4d.gui.QuestionDialog(msg):
                self.asset_instance.instance_asset()
        finally:
            self.doc.EndUndo()
            c4d.EventAdd()

    def select_asset(self):
        """Select the assets of the scene selection in Jiko Bridge."""
        self.doc.StartUndo()
        try:
            self.asset_select.select_asset()
        finally:
            self.doc.EndUndo()
            c4d.EventAdd()

    def preview_asset(self):
        """Store the viewport capture as the preview of the selected asset."""
        if c4d.gui.QuestionDialog(self.asset_preview.preview_message()):
            self.asset_preview.preview_asset()

    def solo(self):
        """Solo mode with history"""
        self.doc.StartUndo()
        try:
            self.asset_solo.solo()
        finally:
            self.doc.EndUndo()
            c4d.EventAdd()

    def open_settings(self):
        """Open the settings dialog."""
        self._settings_dialog.Open(
            dlgtype=c4d.DLG_TYPE_MODAL,
            defaultw=250,
            defaulth=120,
        )

    def show_popup_menu(self):
        """Show the popup menu."""
        bc = c4d.BaseContainer()
        bc.InsData(IDC_POPUP_ACTION_IMPORT, f"Import&i{c4d.ID_MODELING_FLATTEN_TOOL}&")
        bc.InsData(IDC_POPUP_ACTION_EXPORT, f"Export&i{c4d.ID_GLOBALMACHINELIST}&")
        bc.InsData(IDC_POPUP_ACTION_SOLO, f"Solo&i{c4d.RESOURCEIMAGE_EYEACTIVE}&")
        bc.InsData(0, "")
        bc.InsData(IDC_POPUP_ACTION_INSTANCE, f"Instance&i{c4d.Oinstance}&")
        bc.InsData(
            IDC_POPUP_ACTION_SELECT,
            f"Select in Bridge&i{c4d.RESOURCEIMAGE_BROWSER_SEARCH}&",
        )
        bc.InsData(
            IDC_POPUP_ACTION_PREVIEW,
            f"Preview&i{c4d.RESOURCEIMAGE_BASEDRAW}&",
        )
        bc.InsData(0, "")
        bc.InsData(IDC_POPUP_ACTION_SETTINGS, f"Settings&i{c4d.RESOURCEIMAGE_PIN}&")

        res = c4d.gui.ShowPopupDialog(cd=None, bc=bc, x=c4d.MOUSEPOS, y=c4d.MOUSEPOS)

        if res == IDC_POPUP_ACTION_IMPORT:
            self.import_asset()
        elif res == IDC_POPUP_ACTION_INSTANCE:
            self.instance_asset()
        elif res == IDC_POPUP_ACTION_SELECT:
            self.select_asset()
        elif res == IDC_POPUP_ACTION_PREVIEW:
            self.preview_asset()
        elif res == IDC_POPUP_ACTION_EXPORT:
            self.export_asset()
        elif res == IDC_POPUP_ACTION_SOLO:
            self.solo()
        elif res == IDC_POPUP_ACTION_SETTINGS:
            self.open_settings()
