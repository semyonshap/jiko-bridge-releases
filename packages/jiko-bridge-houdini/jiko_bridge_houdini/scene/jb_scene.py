from pathlib import Path

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.jb_types import JbContainer, JbSource
from jiko_bridge_houdini.jb_utils import source_path
from jiko_bridge_houdini.materials.jb_material_importer import JbMaterialImporter
from jiko_bridge_houdini.scene.jb_scene_file import JbSceneFile
from jiko_bridge_houdini.utils.jb_nodes import is_lop_network, network_editor_node, place_asset


class JbScene(JbSceneFile):
    """Houdini implementation of jb_scene operations."""

    up_axis = "Y"

    materials: JbMaterialImporter

    def __init__(self, source: JbSource):
        self._source = source
        self.settings = JbSettings(source)
        self.materials = JbMaterialImporter(source, self)
        self._containers = {}
        self._temp = None
        self._temp_layer = None

    def finish_asset(self, asset: AssetModel) -> None:
        """Place the materials of the container, write its layers, sublayer it into the network."""
        container = self._containers.get(asset)
        if container is None:
            return
        self.bind_materials(container)
        self._save_container(container)
        network = network_editor_node()
        if is_lop_network(network):
            place_asset(network, self.settings.get("cache_path"), asset)

    @property
    def source(self) -> JbSource:
        """The hip file the plugin works in."""
        return self._source

    def import_with_temp(self, file, target: JbContainer) -> None:
        """Import one model file, then author it into the container as a reference."""
        source = source_path(file.filepath)
        if Path(source).suffix.lower() in (".usd", ".usda", ".usdc", ".usdz"):
            path = source
        else:
            with self.temp_source(debug=False) as stage:
                if not self.import_file(file):
                    self.logger.warning("No objects imported for file: %s", file.filepath)
                    return
                root = self.container_root(target)
                geometry = self._save_geometry(stage, target)
                if geometry:
                    self._reference(target, geometry, self.geometry_path(root))
                cameras = self._save_cameras(target)
                if cameras:
                    self._reference(target, cameras, f"{root}/cameras")
                return
        self._reference(target, path, self.geometry_path(self.container_root(target)))

    def export_with_temp(self, _src, _ext):
        """Houdini has no asset export yet."""
        self.logger.warning("Houdini asset export is not implemented.")

    def get_project_filepath(self) -> str | None:
        """Path of the current hip file."""
        return hou.hipFile.path()
