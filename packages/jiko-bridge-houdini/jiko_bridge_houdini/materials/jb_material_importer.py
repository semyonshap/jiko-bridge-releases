"""Import texture channels into a per-asset MaterialX USD layer."""

from __future__ import annotations

from typing import TYPE_CHECKING

from jiko_bridge_client import AssetFile, AssetModel, get_logger
from jiko_bridge_houdini.jb_types import (
    MATERIALS_FILE,
    MATERIALS_PRIM,
    SOCKET_TARGETS,
    JbMaterial,
    JbMaterialImporterBase,
    JbSource,
)
from jiko_bridge_houdini.jb_utils import source_path
from pxr import Tf, Usd, UsdGeom, UsdShade

from .jb_standard_node_material import JbStandardNodeMaterial

if TYPE_CHECKING:
    from jiko_bridge_houdini.scene.jb_scene import JbScene

material_import_logger = get_logger(__name__)


class JbMaterialImporter(JbMaterialImporterBase):
    """Use USD shader prims instead of constructing a Houdini node network."""

    def __init__(self, source: JbSource, scene: JbScene):
        self.source = source
        self.scene = scene
        self._standard = JbStandardNodeMaterial()

    def bind_materials(self, asset: AssetModel) -> None:
        """Bind the material of one finished asset to the geometry naming it.

        A material is addressed by the layer holding it and the name of its
        asset, so the placeholder of that name is looked up directly in each
        open container instead of the geometry being walked for the name.
        """
        if not asset.files_of("material"):
            return
        source_file = self.scene.material_layer(asset)
        if source_file is None:
            return
        name = Tf.MakeValidIdentifier(asset.scene_key)
        material_path = f"{self.scene.asset_root(asset)}/{MATERIALS_PRIM}/{name}"
        for stage in self.scene.open_containers():
            socket = stage.GetPrimAtPath(
                f"{self.scene.container_root(stage)}/{MATERIALS_PRIM}/{name}"
            )
            if socket and socket.HasRelationship(SOCKET_TARGETS):
                self._bind_socket(socket, source_file, material_path)

    def _bind_socket(self, socket: Usd.Prim, source_file: str, material_path: str) -> None:
        """Keep the layer of one material on the stage that binds it, then bind its targets.

        A layer the stage already composes needs no reference: its material is
        there through the stack, and referencing it again would be a cycle.
        """
        stage = socket.GetStage()
        material = UsdShade.Material.Define(stage, socket.GetPath())
        if not any(layer.identifier == source_file for layer in stage.GetUsedLayers()):
            self.scene.reference(socket, source_file, material_path)
        for target in socket.GetRelationship(SOCKET_TARGETS).GetTargets():
            prim = stage.GetPrimAtPath(target)
            if prim:
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(material)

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

        stage = self.scene.asset_stage(asset, MATERIALS_FILE)
        name = asset.scene_key
        scope = stage.GetDefaultPrim().GetPath().AppendChild(MATERIALS_PRIM)
        UsdGeom.Scope.Define(stage, scope)
        material = UsdShade.Material.Define(stage, scope.AppendChild(Tf.MakeValidIdentifier(name)))
        self._standard.apply_channel(material, channel, source_path(file.filepath))
        return material.GetPrim()
