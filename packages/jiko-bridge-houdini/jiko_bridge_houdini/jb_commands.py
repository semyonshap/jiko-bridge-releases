"""Commands of the Houdini plugin: the shared workflows bound to this node."""

from typing import cast

from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.jb_types import (
    JbAssetExporterBase,
    JbAssetImporterBase,
    JbAssetPreviewBase,
    JbAssetSelectBase,
    JbAssetSoloBase,
    JbSource,
)
from jiko_bridge_houdini.scene.jb_scene import JbScene


class JbAssetImporter(JbAssetImporterBase):
    scene_class = JbScene
    settings_class = JbSettings


class JbAssetExporter(JbAssetExporterBase):
    scene_class = JbScene
    settings_class = JbSettings

    def export_asset(self):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbAssetExporter.export_asset is not implemented.")

    def export_message(self):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbAssetExporter.export_message is not implemented.")

    def _collect_data(self):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbAssetExporter._collect_data is not implemented.")

    def _update_asset(self, container):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbAssetExporter._update_asset is not implemented.")

    def _create_new_asset(self, objects):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbAssetExporter._create_new_asset is not implemented.")


class JbAssetPreview(JbAssetPreviewBase):
    """Store the viewport capture as the preview of the selected asset."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetSelect(JbAssetSelectBase):
    """Select the assets of the scene selection in Jiko Bridge."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetSolo(JbAssetSoloBase):
    scene_class = JbScene
    settings_class = JbSettings

    def solo(self) -> None:
        scene = cast(JbScene, self.scene)
        for data in scene.get_selection():
            container = scene.get_container_from_data(data)
            if container is not None:
                scene.attach_container(container)
        super().solo()


class JbCommands:
    """Single entry point of the plugin: the commands the UI calls."""

    def __init__(self, source: JbSource):
        self.source = source
        self.settings = JbSettings(source)
        self.asset_import = JbAssetImporter(source)
        self.asset_export = JbAssetExporter(source)
        self.asset_preview = JbAssetPreview(source)
        self.asset_select = JbAssetSelect(source)
        self.asset_solo = JbAssetSolo(source)

    def import_assets(self) -> None:
        """Import the assets of the selection, or the active asset of the bridge."""
        self.asset_import.import_assets()

    def export_asset(self) -> None:
        """Invoke the exporter placeholder."""
        self.asset_export.export_asset()

    def preview_asset(self) -> None:
        """Store the viewport capture as the preview of the selected asset."""
        self.asset_preview.preview_asset()

    def select_asset(self) -> None:
        """Select the assets of the scene selection in Jiko Bridge."""
        self.asset_select.select_asset()

    def solo(self) -> None:
        """Isolate the assets of the selection."""
        self.asset_solo.solo()
