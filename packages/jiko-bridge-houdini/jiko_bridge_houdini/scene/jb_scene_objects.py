"""Object selection, traversal, copying and transforms."""

import os

import hdefereval
import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.jb_types import (
    JbContainer,
    JbData,
    JbMaterial,
    JbObject,
    JbSceneBase,
)
from pxr import Sdf, Tf, Usd, UsdGeom


class JbSceneObjects(JbSceneBase):
    """Houdini implementation of objects operations."""

    settings: JbSettings
    _containers: dict[AssetModel, Usd.Stage]

    @staticmethod
    def container_root(container: JbContainer) -> str:
        """The root prim of a container, which every path inside it hangs from."""
        return str(container.GetDefaultPrim().GetPath())

    def container_key(self, container: JbContainer) -> str:
        """A container is identified by the cache layer it is authored into."""
        return container.GetRootLayer().identifier

    def _save_container(self, container: JbContainer) -> None:
        """Write every layer of one container that changed."""
        for layer in container.GetLayerStack():
            if layer.dirty and not layer.Save():
                raise hou.NodeError(f"Cannot save asset layer: {layer.identifier}")

    @staticmethod
    def _set_layer_metrics(layer: Sdf.Layer) -> None:
        """Set the stage metrics Houdini expects on a layer it authors."""
        stage = Usd.Stage.Open(layer)
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        layer.framesPerSecond = hou.fps()
        layer.timeCodesPerSecond = hou.fps()

    @staticmethod
    def reference(prim: Usd.Prim, source_file: str, source_path: str) -> None:
        """Reference one prim of a layer onto a prim of the stage that needs it."""
        if prim.HasAuthoredReferences():
            return
        directory = os.path.dirname(prim.GetStage().GetRootLayer().identifier)
        try:
            reference = os.path.relpath(source_file, directory)
        except ValueError:  # Cache directories can be on different drives.
            reference = source_file
        prim.GetReferences().AddReference(reference.replace("\\", "/"), source_path)

    def set_container_visible(self, container: JbContainer, visible: bool | None) -> None:
        """Show, hide or release one container in the viewport, without writing its layer."""
        node = self.source
        network = node.parent()
        if not isinstance(network, hou.LopNetwork):
            return
        root = self.container_root(container)
        with network.viewportOverrides(node) as overrides:
            if visible is None:
                overrides.clear(from_prim=root)
            else:
                overrides.setVisible(node.selectionRule(pattern=root), visible)

    def get_selection(self) -> list[JbData]:
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if not isinstance(viewer, hou.SceneViewer) or not viewer.isViewingSceneGraph():
            return []
        stage = viewer.stage()
        return [
            prim
            for path in viewer.currentSceneGraphSelection()
            if path and (prim := stage.GetPrimAtPath(path)) and prim.IsValid()
        ]

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            hdefereval.executeDeferred(lambda: viewer.curViewport().frameAll())

    def clear_selection(self) -> None:
        """Drop the scene graph selection of the viewer."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            viewer.setCurrentSceneGraphSelection(())

    def is_container(self, obj) -> bool:
        return self.asset_of(obj) is not None

    def is_material(self, obj) -> bool:
        return isinstance(obj, JbObject) and bool(obj) and obj.IsA("Material")

    def is_instance(self, obj) -> bool:
        return isinstance(obj, JbObject) and bool(obj) and obj.IsInstance()

    def instance_root(self, obj) -> JbObject | None:
        """The instance an object sits in, also when the object is a proxy of its contents."""
        if not isinstance(obj, JbObject) or not obj:
            return None
        while obj.IsInstanceProxy():
            obj = obj.GetParent()
        return obj if obj.IsInstance() else None

    def walk(self, root) -> list[JbData]:
        result = []
        for obj in root:
            result.append(obj)
            if isinstance(obj, JbContainer):
                result.extend(self.get_children(obj))
        return result

    def get_children(self, obj) -> list[JbObject | JbContainer]:
        """Every prim a container holds in its layer."""
        if not isinstance(obj, JbContainer):
            return []
        prim = obj.GetPrimAtPath(self.container_root(obj))
        if not prim:
            return []
        prims = Usd.PrimRange(prim, Usd.TraverseInstanceProxies())
        return [item for item in prims if item != prim]

    def get_container_roots(self) -> list[JbContainer]:
        """Every container the scene node holds at its root."""
        stage = self.source.stage()
        if stage is None:
            return []
        containers: list[JbContainer] = []
        for prim in stage.GetPseudoRoot().GetChildren():
            container = self.get_container_from_data(prim)
            if container is not None:
                containers.append(container)
        return containers

    @staticmethod
    def geometry_path(root: str) -> str:
        """Where the geometry of an asset lives inside its container."""
        return f"{root}/geometry"

    def remove_object(self, obj) -> None:
        """Hide the prim of the given object in the layer of its own stage."""
        if not obj:
            return
        stage = obj.GetStage()
        for prefix in obj.GetPath().GetPrefixes():
            prim = stage.GetPrimAtPath(prefix)
            if prim and prim.IsInstance():
                prim.SetInstanceable(False)
        UsdGeom.Imageable(stage.OverridePrim(obj.GetPath())).MakeInvisible()

    def rename_object(self, obj: JbObject, name: str) -> None:
        """Move the spec of one prim onto a new name in the layer that defines it."""
        name = Tf.MakeValidIdentifier(name)
        if not obj or not obj.IsValid() or obj.GetName() == name:
            return
        path = obj.GetPath()
        stage = obj.GetStage()
        layers = set(stage.GetLayerStack())
        layer = next((spec.layer for spec in obj.GetPrimStack() if spec.layer in layers), None)
        if layer is None:
            self.logger.warning("Cannot rename %s to %s", path, name)
            return
        edit = Sdf.BatchNamespaceEdit()
        edit.Add(path, path.GetParentPath().AppendChild(name))
        if not layer.Apply(edit):
            self.logger.warning("Cannot rename %s to %s", path, name)
            return
        renamed = path.GetParentPath().AppendChild(name)
        for prim in Usd.PrimRange(stage.GetPseudoRoot()):
            for relationship in prim.GetRelationships():
                targets = relationship.GetTargets()
                if path in targets:
                    relationship.SetTargets(
                        [renamed if target == path else target for target in targets]
                    )

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        """The selected material sockets, which are the materials of the scene."""
        return [obj for obj in objects if isinstance(obj, JbObject) and obj and obj.IsA("Material")]

    @staticmethod
    def _subsets(obj: Usd.Prim) -> list[Usd.Prim]:
        """The material subsets of one mesh, in the order they were authored."""
        return [child for child in obj.GetChildren() if child.IsA("GeomSubset")]

    def move_objects_to_container(self, _objects: list[JbObject], _container: JbContainer) -> None:
        """Houdini places its objects by prim path instead of re-parenting them."""
        self.logger.warning("Houdini object move is not implemented.")

    def get_parent(self, _obj: JbData) -> None:
        """Prims of a layer are authored flat, so an object has no parent there."""
        return None
