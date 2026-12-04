from pathlib import Path

import hou

from jiko_bridge_client import AssetModel

from jiko_bridge_houdini.jb_types import JbContainer, JbSource
from jiko_bridge_houdini.jb_utils import source_path
from jiko_bridge_houdini.materials.jb_material_importer import JbMaterialImporter
from jiko_bridge_houdini.scene.jb_scene_file import JbSceneFile


class JbScene(JbSceneFile):
    """Houdini implementation of jb_scene operations."""

    materials: JbMaterialImporter

    def __init__(self, source: JbSource):
        super().__init__(source)
        self.materials = JbMaterialImporter(source, self.usd_scene)
        self._temp = None
        self._temp_layer = None

    def finish_asset(self, asset: AssetModel) -> None:
        """Place the materials of the container, write its layers, sublayer it into the scene."""
        container = self._containers.get(asset)
        if container is None:
            container = self.get_container(asset)
        if container is None:
            return
        self.usd_scene.bind_materials(container)
        self.usd_scene.save_container(container)
        self.attach_container(container)

    def import_with_temp(self, file, target: JbContainer) -> None:
        """Import one model file, then author it into the container as a reference."""
        source = source_path(file.filepath)
        if Path(source).suffix.lower() in (".usd", ".usda", ".usdc", ".usdz"):
            path = source
        else:
            with self.temp_source(debug=False) as stage:
                if not self.import_file(file):
                    self.logger.warning(
                        "No objects imported for file: %s", file.filepath
                    )
                    return
                root = self.usd_scene.container_root(target)
                geometry = self._save_geometry(stage, target)
                if geometry:
                    self._reference(
                        target, geometry, self.usd_scene.geometry_path(root)
                    )
                cameras = self._save_cameras(target)
                if cameras:
                    self._reference(target, cameras, f"{root}/cameras")
                return
        self._reference(
            target,
            path,
            self.usd_scene.geometry_path(self.usd_scene.container_root(target)),
        )

    def export_with_temp(self, _src, _ext):
        """Houdini has no asset export yet."""
        self.logger.warning("Houdini asset export is not implemented.")

    def get_project_filepath(self) -> str | None:
        """Path of the current hip file."""
        return hou.hipFile.path()
