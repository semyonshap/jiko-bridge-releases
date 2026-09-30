"""Import texture channels into a per-asset MaterialX USD layer."""

from jiko_bridge_client import AssetFile, AssetModel, get_logger
from jiko_bridge_houdini.jb_types import (
    MATERIALS_FILE,
    MATERIALS_PRIM,
    JbMaterial,
    JbMaterialImporterBase,
    JbSource,
)
from jiko_bridge_houdini.jb_utils import source_path
from jiko_bridge_houdini.scene.jb_scene import JbScene
from pxr import Tf, UsdGeom, UsdShade

from .jb_standard_node_material import JbStandardNodeMaterial

material_import_logger = get_logger(__name__)


class JbMaterialImporter(JbMaterialImporterBase):
    """Use USD shader prims instead of constructing a Houdini node network."""

    def __init__(self, source: JbSource, scene: JbScene | None = None):
        self.source = source
        self.scene = scene if scene is not None else JbScene(source)
        self._standard = JbStandardNodeMaterial()

    def get_material_name(self, material: JbMaterial) -> str | None:
        """Return the original name, preserving spaces and non-ASCII characters."""
        if not material:
            return None
        prim = material.GetPrim()
        return str(prim.GetMetadata("displayName") or prim.GetName())

    def set_material_name(self, material: JbMaterial, name: str) -> None:
        """Update the display name while keeping paths and bindings stable."""
        if material:
            material.GetPrim().SetMetadata("displayName", name)
            self.scene.finish_asset(material.GetPrim().GetStage())

    def import_material(self, asset: AssetModel, file: AssetFile) -> JbMaterial | None:
        """Add one texture channel and save it in mtl.usd next to the asset layer."""
        if not file.asset_type or not file.filepath:
            material_import_logger.error("Material file is missing type or path")
            return None
        channel = file.asset_type.lower()
        if not callable(getattr(self._standard, f"_wire_{channel}", None)):
            material_import_logger.warning("Unsupported material channel: %s", channel)
            return None

        stage = self.scene.asset_stage(asset, MATERIALS_FILE)
        name = f"{asset.pack_name}__{asset.asset_name}"
        scope = stage.GetDefaultPrim().GetPath().AppendChild(MATERIALS_PRIM)
        UsdGeom.Scope.Define(stage, scope)
        material = UsdShade.Material.Define(stage, scope.AppendChild(Tf.MakeValidIdentifier(name)))
        material.GetPrim().SetMetadata("displayName", name)
        self._standard.apply_channel(material, channel, source_path(file.filepath))
        self.scene.finish_asset(stage)
        return material
