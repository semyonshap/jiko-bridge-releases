# pylint: disable=duplicate-code

from .jb_settings import JbSettings
from .jb_types import (
    JbAssetExporterBase,
    JbAssetImporterBase,
    JbAssetInstanceBase,
    JbAssetPreviewBase,
    JbAssetSelectBase,
    JbAssetSoloBase,
)
from .scene.jb_scene import JbScene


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
    """Export asset class"""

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
    """Isolate the selected asset collections."""

    scene: JbScene
    scene_class = JbScene
    settings_class = JbSettings


class JbCommands:
    """Single entry point of the plugin: the commands the UI calls."""

    def __init__(self, source, settings=None):
        settings = JbSettings(source) if settings is None else settings
        self.asset_import = JbAssetImporter(source, settings)
        self.asset_export = JbAssetExporter(source, settings)
        self.asset_instance = JbAssetInstance(source, settings)
        self.asset_select = JbAssetSelect(source, settings)
        self.asset_preview = JbAssetPreview(source, settings)
        self.asset_solo = JbAssetSolo(source, settings)
