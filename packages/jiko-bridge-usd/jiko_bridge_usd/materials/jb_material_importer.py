"""Import texture channels into a per-asset MaterialX USD layer."""

from __future__ import annotations

import os

from jiko_bridge_client import AssetFile, AssetModel, get_logger
from jiko_bridge_usd.jb_types import JbMaterialImporterBase
from jiko_bridge_usd.materials.jb_standard_node_material import JbStandardNodeMaterial
from pxr import Tf, UsdGeom, UsdShade

material_import_logger = get_logger(__name__)


def _source_path(path: str | None) -> str:
    """Expand environment variables of a texture path and normalise its separators."""
    return os.path.abspath(os.path.expandvars(path or "")).replace("\\", "/")


class JbMaterialImporter(JbMaterialImporterBase):
    """Use USD shader prims instead of constructing a DCC node network."""

    def __init__(self, source, scene):
        self.source = source
        self.scene = scene
        self._standard = JbStandardNodeMaterial()

    def get_material_name(self, material) -> str | None:
        """The prim name of the material, which is its identity on the stage."""
        if not material:
            return None
        return material.GetName()

    def import_material(self, asset: AssetModel, file: AssetFile):
        """Add one texture channel and save it in mtl.usd next to the asset layer."""
        if not file.asset_type or not file.filepath:
            material_import_logger.error("Material file is missing type or path")
            return None
        channel = file.asset_type.lower()
        if not callable(getattr(self._standard, f"_wire_{channel}", None)):
            material_import_logger.warning("Unsupported material channel: %s", channel)
            return None

        with self.scene.layer_source(asset, "mtl.usd") as stage:
            name = asset.scene_key
            scope = stage.GetDefaultPrim().GetPath().AppendChild("materials")
            UsdGeom.Scope.Define(stage, scope)
            material = UsdShade.Material.Define(
                stage, scope.AppendChild(Tf.MakeValidIdentifier(name))
            )
            self.scene.write_asset(material.GetPrim(), asset)
            self._standard.apply_channel(material, channel, _source_path(file.filepath))
        return material.GetPrim()
