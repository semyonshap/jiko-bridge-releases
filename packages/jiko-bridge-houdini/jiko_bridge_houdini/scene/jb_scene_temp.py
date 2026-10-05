"""Temporary scenes used while importing model files."""

import os
from contextlib import contextmanager
from typing import Generator, Optional

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_types import (
    GEOMETRY_FILE,
    MATERIAL_PATHS,
    MATERIALS_PRIM,
    SOCKET_TARGETS,
    JbContainer,
)
from jiko_bridge_houdini.scene.jb_scene_instance import JbSceneInstance
from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade


class JbSceneTemp(JbSceneInstance):
    """Houdini implementation of temp operations."""

    _temp: Optional[Usd.Stage]
    _temp_layer: Optional[str]

    @property
    def _temp_stage(self) -> Usd.Stage:
        """The temporary stage of the running import, which must be open."""
        if self._temp is None:
            raise hou.NodeError("A model import needs a temporary scene.")
        return self._temp

    def asset_layer(self, asset: AssetModel, file_name: str) -> Sdf.Layer:
        """One named layer of an asset, kept next to the root layer of that asset."""
        root = self.create_container(asset).GetRootLayer()
        path = os.path.join(os.path.dirname(root.identifier), file_name).replace("\\", "/")
        layer = Sdf.Layer.Find(path)
        if layer is None:
            layer = (
                Sdf.Layer.FindOrOpen(path) if os.path.isfile(path) else Sdf.Layer.CreateNew(path)
            )
        if layer is None:
            raise hou.NodeError(f"Cannot open asset layer: {path}")
        if file_name not in root.subLayerPaths:  # type: ignore[operator]
            root.subLayerPaths.append(file_name)
            if self.settings.override and layer.rootPrims:
                layer.Clear()
        return layer

    @contextmanager
    def layer_source(self, asset: AssetModel, file_name: str) -> Generator[Usd.Stage, None, None]:
        """Author into one named layer of an asset, then return to its root layer."""
        stage = self.create_container(asset)
        target = stage.GetEditTarget()
        stage.SetEditTarget(Usd.EditTarget(self.asset_layer(asset, file_name)))
        try:
            yield stage
        finally:
            stage.SetEditTarget(target)

    @contextmanager
    def temp_source(self, debug: bool = False) -> Generator[Usd.Stage, None, None]:
        """Swap in the isolated in-memory stage one model file is converted in."""
        self._temp = Usd.Stage.CreateInMemory()
        self._temp_layer = None
        try:
            yield self._temp
        finally:
            if not debug and self._temp_layer:
                hou.lop.removeLockedGeometry(self._temp_layer)
            self._temp = None
            self._temp_layer = None

    def _save_geometry(self, converted: Usd.Stage, container: JbContainer) -> str:
        """Write the converted geometry as one usdc next to the layer of its container."""
        converted.SetEditTarget(converted.GetSessionLayer())
        directory = os.path.dirname(container.GetRootLayer().identifier)
        path = os.path.join(directory, GEOMETRY_FILE)
        if not converted.Flatten().Export(path):
            raise hou.NodeError(f"Cannot write asset geometry: {path}")
        return path

    def _reference_geometry(self, container: JbContainer, source: str) -> None:
        """Reference a converted file as the geometry of a container, one prim per root."""
        parent = self.geometry_path(self.container_root(container))
        UsdGeom.Scope.Define(container, parent)
        original = Usd.Stage.Open(source)
        if original is None:
            raise hou.NodeError(f"Cannot open USD source: {source}")
        for root in original.GetPseudoRoot().GetChildren():
            if root.GetName() == "HoudiniLayerInfo":
                continue
            prim = container.DefinePrim(f"{parent}/{root.GetName()}")
            self.reference(prim, source, str(root.GetPath()))
            self.primvar_to_subset(prim)
            self.create_sockets(prim)

    def primvar_to_subset(self, root: Usd.Prim) -> None:
        """Keep the per-face material of the geometry as one subset per material."""
        for mesh in Usd.PrimRange(root):
            if not mesh.IsA("Mesh") or mesh.IsInstanceProxy():
                continue
            names: list[str] = []
            for attribute_name in MATERIAL_PATHS:
                attribute = mesh.GetAttribute(attribute_name)
                value = attribute.Get() if attribute else None
                if value is None:
                    continue
                values = [value] if isinstance(value, str) else list(value)
                names = [str(item).rsplit("/", 1)[-1] for item in values if item]
                break
            if not names:
                continue
            geometry = UsdGeom.Mesh(mesh)
            size = geometry.GetFaceCount()
            if len(names) == 1 and size > 1:
                names = names * size
            faces: dict[str, list[int]] = {}
            for index, name in enumerate(names[:size]):
                faces.setdefault(Tf.MakeValidIdentifier(name), []).append(index)
            if not faces:
                continue
            for subset_name, indices in faces.items():
                UsdGeom.Subset.CreateGeomSubset(
                    geometry,
                    subset_name,
                    UsdGeom.Tokens.face,
                    indices,
                    UsdShade.Tokens.materialBind,
                )
            for attribute_name in MATERIAL_PATHS:
                attribute = mesh.GetAttribute(attribute_name)
                if attribute:
                    attribute.Set(Sdf.ValueBlock())

    def create_sockets(self, root: Usd.Prim) -> None:
        """Author one placeholder per material the geometry of a container asks for."""
        for mesh in Usd.PrimRange(root):
            if not mesh.IsA("Mesh") or mesh.IsInstanceProxy():
                continue
            for name, targets in self._socket_targets(mesh).items():
                socket = self._socket(mesh.GetStage(), name)
                relationship = socket.GetRelationship(SOCKET_TARGETS) or socket.CreateRelationship(
                    SOCKET_TARGETS, custom=True
                )
                paths = list(relationship.GetTargets())
                for target in targets:
                    if target.GetPath() not in paths:
                        paths.append(target.GetPath())
                relationship.SetTargets(paths)

    def _socket(self, container: JbContainer, name: str) -> Usd.Prim:
        """The placeholder of one material under the materials scope of a container."""
        root = self.container_root(container)
        UsdGeom.Scope.Define(container, f"{root}/{MATERIALS_PRIM}")
        return container.DefinePrim(f"{root}/{MATERIALS_PRIM}/{Tf.MakeValidIdentifier(name)}")

    def _socket_targets(self, mesh: Usd.Prim) -> dict[str, list[Usd.Prim]]:
        """The prims every material named by one mesh binds to."""
        subsets = self._subsets(mesh)
        if not subsets:
            bound, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
            return {bound.GetPrim().GetName(): [mesh]} if bound else {}
        if len(subsets) == 1:
            return {subsets[0].GetName(): [mesh]}
        return {subset.GetName(): [subset] for subset in subsets}
