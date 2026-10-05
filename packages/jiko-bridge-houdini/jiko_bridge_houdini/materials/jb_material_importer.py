"""Import texture channels into a per-asset MaterialX USD layer."""

from __future__ import annotations

from jiko_bridge_client import AssetFile, AssetModel, get_logger
from jiko_bridge_houdini.jb_types import (
    MATERIALS_FILE,
    MATERIALS_PRIM,
    JbMaterial,
    JbMaterialImporterBase,
    JbSceneBase,
    JbSource,
)
from jiko_bridge_houdini.jb_utils import source_path
from pxr import Tf, UsdGeom, UsdShade

from .jb_standard_node_material import JbStandardNodeMaterial

material_import_logger = get_logger(__name__)


class JbMaterialImporter(JbMaterialImporterBase):
    """Use USD shader prims instead of constructing a Houdini node network."""

    def __init__(self, source: JbSource, scene: JbSceneBase):
        self.source = source
        self.scene = scene
        self._standard = JbStandardNodeMaterial()

    def get_material_name(self, material: JbMaterial) -> str | None:
        """The prim name of the material, which is its identity on the stage."""
        if not material:
            return None
        return material.GetName()

    def set_material_name(self, material: JbMaterial, name: str) -> None:
        """Name the material placeholder after the asset it resolved to."""
        if material:
            self.scene.rename_prim(material, Tf.MakeValidIdentifier(name))

    def import_material(self, asset: AssetModel, file: AssetFile) -> JbMaterial | None:
        """Add one texture channel and save it in mtl.usd next to the asset layer."""
        if not file.asset_type or not file.filepath:
            material_import_logger.error("Material file is missing type or path")
            return None
        channel = file.asset_type.lower()
        if not callable(getattr(self._standard, f"_wire_{channel}", None)):
            material_import_logger.warning("Unsupported material channel: %s", channel)
            return None

        with self.scene.layer_source(asset, MATERIALS_FILE) as stage:
            name = asset.scene_key
            scope = stage.GetDefaultPrim().GetPath().AppendChild(MATERIALS_PRIM)
            UsdGeom.Scope.Define(stage, scope)
            material = UsdShade.Material.Define(
                stage, scope.AppendChild(Tf.MakeValidIdentifier(name))
            )
            self._standard.apply_channel(material, channel, source_path(file.filepath))
        return material.GetPrim()
