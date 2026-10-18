"""Temporary scenes used while importing model files."""

import os
from contextlib import contextmanager
from typing import Generator, Optional

import hou
from jiko_bridge_houdini.jb_types import JbContainer
from jiko_bridge_houdini.scene.jb_scene_container import JbSceneContainer
from pxr import Tf, Usd, UsdGeom, UsdShade


class JbSceneTemp(JbSceneContainer):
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

    @contextmanager
    def temp_source(self, debug: bool = False) -> Generator[Usd.Stage, None, None]:
        """Swap in the isolated in-memory stage one model file is converted in."""
        self._temp = Usd.Stage.CreateInMemory()
        self._cameras = Usd.Stage.CreateInMemory()
        self._temp_layer = None
        self.usd_scene.set_layer_metrics(self._cameras.GetRootLayer())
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
            self.usd_scene.reference(target, source, str(prim.GetPath()))
            self.create_sockets(target)

    def create_sockets(self, root: Usd.Prim) -> None:
        """Bind the geometry of a container to one placeholder material per name it asks for."""
        stage = root.GetStage()
        scope = f"{self.usd_scene.container_root(stage)}/materials"
        UsdGeom.Scope.Define(stage, scope)
        for mesh in Usd.PrimRange(root):
            if not mesh.IsA("Mesh") or mesh.IsInstanceProxy():
                continue
            subsets = self.usd_scene.subsets(mesh)
            targets: dict[str, list[Usd.Prim]] = {}
            if subsets:
                targets = {subset.GetName(): [subset] for subset in subsets}
            else:
                bound, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
                if bound:
                    targets = {bound.GetPrim().GetName(): [mesh]}
            for name, bound_prims in targets.items():
                path = f"{scope}/{Tf.MakeValidIdentifier(name)}"
                material = UsdShade.Material.Define(stage, path)
                for target in bound_prims:
                    UsdShade.MaterialBindingAPI.Apply(target).Bind(material)
