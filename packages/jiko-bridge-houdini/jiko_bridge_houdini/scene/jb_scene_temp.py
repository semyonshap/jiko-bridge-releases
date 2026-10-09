"""Temporary scenes used while importing model files."""

import os
from contextlib import contextmanager
from typing import Generator, Optional, cast

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_types import JbContainer
from jiko_bridge_houdini.scene.jb_scene_instance import JbSceneInstance
from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade


class JbSceneTemp(JbSceneInstance):
    """Houdini implementation of temp operations."""

    _temp: Optional[Usd.Stage]
    _temp_layer: Optional[str]
    _cameras: Optional[Usd.Stage]

    @property
    def _temp_stage(self) -> Usd.Stage:
        """The temporary stage of the running import, which must be open."""
        if self._temp is None:
            raise hou.NodeError("A model import needs a temporary scene.")
        return self._temp

    @property
    def _cameras_stage(self) -> Usd.Stage:
        """The isolated stage the cameras of the running import are authored in."""
        if self._cameras is None:
            raise hou.NodeError("A model import needs a temporary scene.")
        return self._cameras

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
        sub_layers = cast(list[str], root.subLayerPaths)
        if file_name not in sub_layers:
            sub_layers.append(file_name)
            if self.settings.get_override() and layer.rootPrims:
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
        self._cameras = Usd.Stage.CreateInMemory()
        self._temp_layer = None
        self._set_layer_metrics(self._cameras.GetRootLayer())
        try:
            yield self._temp
        finally:
            if self._temp_layer and not debug:
                hou.lop.removeLockedGeometry(self._temp_layer)
            self._temp = None
            self._cameras = None
            self._temp_layer = None

    def _save_geometry(self, converted: Usd.Stage, container: JbContainer) -> Optional[str]:
        """Write the converted geometry as one usdc next to the layer of its container."""
        if not converted.GetPseudoRoot().GetChildren():
            return None
        converted.SetEditTarget(converted.GetSessionLayer())
        directory = os.path.dirname(container.GetRootLayer().identifier)
        path = os.path.join(directory, "geo.usdc")
        if not converted.Flatten().Export(path):
            raise hou.NodeError(f"Cannot write asset geometry: {path}")
        return path

    def _save_cameras(self, container: JbContainer) -> Optional[str]:
        """Write the cameras of the running import as their own usd next to its container."""
        stage = self._cameras_stage
        if not stage.GetPseudoRoot().GetChildren():
            return None
        directory = os.path.dirname(container.GetRootLayer().identifier)
        path = os.path.join(directory, "cameras.usd")
        if not stage.Flatten().Export(path):
            raise hou.NodeError(f"Cannot write asset cameras: {path}")
        return path

    def _reference(self, container: JbContainer, source: str, parent: str) -> None:
        """Reference every root of one converted file under one scope of a container."""
        original = Usd.Stage.Open(source)
        if original is None:
            raise hou.NodeError(f"Cannot open USD source: {source}")
        roots = [
            prim
            for prim in original.GetPseudoRoot().GetChildren()
            if prim.GetName() != "HoudiniLayerInfo"
        ]
        if not roots:
            return
        UsdGeom.Scope.Define(container, parent)
        for prim in roots:
            target = container.DefinePrim(f"{parent}/{prim.GetName()}")
            self.reference(target, source, str(prim.GetPath()))
            self.create_sockets(target)

    def create_sockets(self, root: Usd.Prim) -> None:
        """Author one placeholder per material the geometry of a container asks for."""
        for mesh in Usd.PrimRange(root):
            if not mesh.IsA("Mesh") or mesh.IsInstanceProxy():
                continue
            for name, targets in self._socket_targets(mesh).items():
                socket = self._socket(mesh.GetStage(), name)
                relationship = socket.GetRelationship(
                    "jikoBindingTargets"
                ) or socket.CreateRelationship("jikoBindingTargets", custom=True)
                paths = list(relationship.GetTargets())
                for target in targets:
                    if target.GetPath() not in paths:
                        paths.append(target.GetPath())
                relationship.SetTargets(paths)

    def _socket(self, container: JbContainer, name: str) -> Usd.Prim:
        """The placeholder of one material under the materials scope of a container."""
        root = self.container_root(container)
        UsdGeom.Scope.Define(container, f"{root}/materials")
        return container.DefinePrim(f"{root}/materials/{Tf.MakeValidIdentifier(name)}")

    def _socket_targets(self, mesh: Usd.Prim) -> dict[str, list[Usd.Prim]]:
        """The prims every material named by one mesh binds to."""
        subsets = self._subsets(mesh)
        if not subsets:
            bound, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
            return {bound.GetPrim().GetName(): [mesh]} if bound else {}
        if len(subsets) == 1:
            return {subsets[0].GetName(): [mesh]}
        return {subset.GetName(): [subset] for subset in subsets}
