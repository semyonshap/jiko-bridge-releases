
import bpy

from jiko_bridge_client import AssetModel, JbExportResult

from ..jb_settings import JbSettings
from ..jb_types import JbSource
from ..materials.jb_material_importer import JbMaterialImporter
from .jb_scene_temp import JBSceneTemp


class JbScene(JBSceneTemp):
    """High-level operations for the active Blender scene."""

    up_axis = "Y"

    def __init__(self, source: JbSource):
        self._source = source
        self.settings = JbSettings(source)
        self.materials = JbMaterialImporter(source, self)

    @property
    def source(self) -> JbSource:
        if self._source is not None:
            return self._source
        return bpy.context

    @property
    def meters_per_unit(self) -> float:
        """Metres in one Blender unit of the source scene."""
        return self.source.scene.unit_settings.scale_length

    def configure_new_scene(self, scene: bpy.types.Scene) -> None:
        """Apply the units of this scene to a new Blender scene."""
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.scale_length = self.meters_per_unit
        scene.unit_settings.length_unit = "METERS"

    def finish_asset(self, asset: AssetModel) -> None:
        """Merge the duplicates Blender makes when one material is imported again."""
        if asset.files_of("material"):
            self.merge_duplicates_materials(asset.scene_key)

    def import_with_temp(self, file, target) -> None:
        with self.temp_source(debug=False) as temp:
            with self._view3d_context(temp):
                if not self.import_file(file):
                    self.logger.warning(
                        "No objects imported for file: %s", file.filepath
                    )
                    return

            self._copy_source([temp.collection], target)

    def export_with_temp(self, src, ext) -> JbExportResult:
        with self.temp_source(src, debug=False) as temp:
            col = temp.collection
            if not col or not col.objects:
                self.logger.warning("No objects to export.")
                return None
            copies = list(col.objects)
            self.replace_instances_with_placeholders(copies, temp)

            with self._view3d_context(temp):
                return self.export_file(ext)

    def get_project_filepath(self) -> str | None:
        """Get the current Blender project file path."""
        filepath = bpy.data.filepath
        if not filepath:
            self.logger.warning("Current Blender project is not saved.")
            return None
        return filepath
