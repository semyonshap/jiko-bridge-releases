# pylint: disable=duplicate-code
from jiko_bridge_c4d.jb_settings import JbSettings
from jiko_bridge_c4d.jb_types import (
    JbAssetExporterBase,
    JbAssetImporterBase,
    JbAssetInstanceBase,
    JbAssetPreviewBase,
    JbAssetSelectBase,
    JbAssetSoloBase,
    JbSource,
)
from jiko_bridge_c4d.scene.jb_scene import JbScene


class JbAssetImporter(JbAssetImporterBase):
    """Handles importing assets from Jiko Bridge into scene."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetInstance(JbAssetInstanceBase):
    """Handles instancing Jiko Bridge assets in the scene."""

    scene_class = JbScene
    settings_class = JbSettings
    importer_class = JbAssetImporter


class JbAssetExporter(JbAssetExporterBase):
    """Exports assets to Jiko Bridge."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetSelect(JbAssetSelectBase):
    """Select the assets of the scene selection in Jiko Bridge."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetPreview(JbAssetPreviewBase):
    """Store the viewport capture as the preview of the selected asset."""

    scene_class = JbScene
    settings_class = JbSettings


class JbAssetSolo(JbAssetSoloBase):
    """Isolate the selected asset containers."""

    scene: JbScene
    scene_class = JbScene
    settings_class = JbSettings
    history_size = 10

    def after_solo(self, containers) -> None:
        """Hide the Assets root while containers are soloed, so the defaults disappear with it."""
        root = self.source.SearchObject("Assets")
        if root is None:
            return
        self.scene.set_visible(root, False if containers else None)


class JbCommands:
    """Main command for headless execution."""

    def __init__(self, source: JbSource, settings: JbSettings | None = None):
        settings = JbSettings(source) if settings is None else settings
        self.asset_import = JbAssetImporter(source, settings)
        self.asset_export = JbAssetExporter(source, settings)
        self.asset_instance = JbAssetInstance(source, settings)
        self.asset_select = JbAssetSelect(source, settings)
        self.asset_preview = JbAssetPreview(source, settings)
        self.asset_solo = JbAssetSolo(source, settings)
