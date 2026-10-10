"""Object selection, traversal, copying and transforms."""

import os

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
from jiko_bridge_houdini.jb_utils import absolute_path
from jiko_bridge_houdini.utils.jb_nodes import is_lop_network, network_editor_node
from pxr import Sdf, Usd, UsdGeom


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

    def set_container_visibility(self, container: JbContainer, visible: bool | None) -> None:
        """Show, hide or release one container in its own layer."""
        imageable = UsdGeom.Imageable(container.OverridePrim(self.container_root(container)))
        attribute = imageable.GetVisibilityAttr()
        if visible is None:
            attribute.Clear()
        elif visible:
            imageable.MakeVisible()
        else:
            imageable.MakeInvisible()

    def get_selection(self) -> list[JbData]:
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if not isinstance(viewer, hou.SceneViewer) or not viewer.isViewingSceneGraph():
            return []
        roots = {
            path.strip("/").split("/")[0]
            for path in viewer.currentSceneGraphSelection()
            if path
        }
        if not roots:
            return []
        return [
            container
            for container in self._network_containers()
            if container.GetDefaultPrim() and container.GetDefaultPrim().GetName() in roots
        ]

    @staticmethod
    def _network_containers() -> list[JbContainer]:
        """The cache layers the sublayer nodes of the current LOP network bring in."""
        network = network_editor_node()
        if not is_lop_network(network):
            return []
        containers: list[JbContainer] = []
        for node in network.children():
            if node.type().name() != "sublayer":
                continue
            parm = node.parm("filepath1")
            layer = Sdf.Layer.FindOrOpen(absolute_path(parm.evalAsString())) if parm else None
            if layer is not None:
                containers.append(Usd.Stage.Open(layer))
        return containers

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
        prim = obj.GetPrimAtPath(self.geometry_path(self.container_root(obj)))
        if not prim:
            return []
        prims = Usd.PrimRange(prim, Usd.TraverseInstanceProxies())
        return [item for item in prims if item != prim]

    @staticmethod
    def geometry_path(root: str) -> str:
        """Where the geometry of an asset lives inside its container."""
        return f"{root}/geometry"

    def release_instance(self, obj) -> None:
        """De-instance every instanceable ancestor of a prim, so that it can be edited."""
        if not obj:
            return
        stage = obj.GetStage()
        for prefix in obj.GetPath().GetPrefixes():
            prim = stage.GetPrimAtPath(prefix)
            if prim and prim.IsInstance():
                prim.SetInstanceable(False)

    def remove_object(self, obj) -> None:
        """Hide the prim of the given object in the layer of its own stage."""
        if not obj:
            return
        self.release_instance(obj)
        container = obj.GetStage()
        UsdGeom.Imageable(container.OverridePrim(obj.GetPath())).MakeInvisible()

    def rename_prim(self, prim: Usd.Prim, name: str) -> None:
        """Move the spec of one prim onto a new name in the layer that holds it."""
        if not prim or not prim.IsValid() or prim.GetName() == name:
            return
        path = prim.GetPath()
        edit = Sdf.BatchNamespaceEdit()
        edit.Add(path, path.GetParentPath().AppendChild(name))
        if not prim.GetStage().GetRootLayer().Apply(edit):
            raise hou.NodeError(f"Cannot rename the placeholder: {path}")

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        """Read the material placeholders the containers of the given objects hold."""
        materials: list[JbMaterial] = []
        for container in self.get_containers_from_objects(objects):
            root = self.container_root(container)
            scope = container.GetPrimAtPath(f"{root}/materials")
            if not scope:
                continue
            materials.extend(
                prim for prim in scope.GetChildren() if prim.HasRelationship("jikoBindingTargets")
            )
        return materials

    @staticmethod
    def _subsets(obj: Usd.Prim) -> list[Usd.Prim]:
        """The material subsets of one mesh, in the order they were authored."""
        return [child for child in obj.GetChildren() if child.IsA("GeomSubset")]

    def move_objects_to_container(self, _objects: list[JbObject], _container: JbContainer) -> None:
        """Houdini places its objects by prim path instead of re-parenting them."""
        self.logger.warning("Houdini object move is not implemented.")

    def get_depth(self, _obj: JbData) -> int:
        """Every prim of a layer is authored in order, so there is no depth to sort by."""
        return 0
