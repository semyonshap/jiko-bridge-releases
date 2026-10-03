"""Object selection, traversal, copying and transforms."""

import os

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.jb_types import (
    GEOMETRY_PRIM,
    MATERIALS_PRIM,
    SOCKET_TARGETS,
    JbContainer,
    JbData,
    JbMaterial,
    JbObject,
    JbSceneBase,
)
from jiko_bridge_houdini.utils.jb_utils_params import node_assets
from pxr import Sdf, Usd, UsdGeom, UsdShade


class JbSceneObjects(JbSceneBase):
    """Houdini implementation of objects operations."""

    node: hou.OpNode
    settings: JbSettings
    _containers: dict[str, Usd.Stage]

    @staticmethod
    def container_root(container: JbContainer) -> str:
        """The root prim of a container, which every path inside it hangs from."""
        return str(container.GetDefaultPrim().GetPath())

    def container_key(self, container: JbContainer) -> str:
        """A container is identified by the cache layer it is authored into."""
        return container.GetRootLayer().identifier

    def _save_container(self, container: JbContainer) -> None:
        """Write the layer of one container to disk when it changed."""
        layer = container.GetRootLayer()
        if not layer.dirty:
            return
        if not layer.Save():
            raise hou.NodeError(f"Cannot save asset layer: {layer.identifier}")

    def _save_layers(self) -> None:
        """Write all opened asset layers, including geometry and material layers."""
        for container in self._containers.values():
            self._save_container(container)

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
        """Reference one prim of a layer onto a prim of the stage that needs it.

        The path is authored relative to the layer holding the referencing prim,
        so a cache keeps working when it is moved as a whole. A prim is
        referenced once, so repeated passes over the same geometry are safe.
        """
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

    def recorded_assets(self) -> list[AssetModel]:
        """Every asset the node records, in parameter order."""
        return node_assets(self.node)

    def get_selection(self) -> list[JbData]:
        """One container per complete asset entry of the node."""
        containers: list[JbData] = []
        for asset in self.recorded_assets():
            container = self.get_container(asset)
            containers.append(container if container is not None else self.create_container(asset))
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
        return f"{root}/{GEOMETRY_PRIM}"

    def remove_object(self, obj) -> None:
        """Turn off the prim of the given object in the layer of its own stage."""
        if not obj:
            return
        container = obj.GetStage()
        # An instance proxy cannot be edited, so the placeholders it holds are released first.
        for prefix in obj.GetPath().GetPrefixes():
            prim = container.GetPrimAtPath(prefix)
            if prim and prim.IsInstance():
                prim.SetInstanceable(False)
        container.OverridePrim(obj.GetPath()).SetActive(False)

    def rename_prim(self, prim: Usd.Prim, name: str) -> None:
        """Move the spec of one prim onto a new name in the layer that holds it.

        A placeholder is authored in the layer of its own container, so the
        rename is one spec copy inside that layer, not a composition edit.
        """
        if not prim or not prim.IsValid() or prim.GetName() == name:
            return
        layer = prim.GetStage().GetRootLayer()
        path = prim.GetPath()
        Sdf.CopySpec(layer, path, layer, path.GetParentPath().AppendChild(name))
        layer.RemovePrim(path)

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        """Read the material placeholders the containers of the given objects hold."""
        materials: list[JbMaterial] = []
        for container in self.get_containers_from_objects(objects):
            root = self.container_root(container)
            scope = container.GetPrimAtPath(f"{root}/{MATERIALS_PRIM}")
            if not scope:
                continue
            materials.extend(
                prim for prim in scope.GetChildren() if prim.HasRelationship(SOCKET_TARGETS)
            )
        return materials

    @staticmethod
    def _subsets(obj: Usd.Prim) -> list[Usd.Prim]:
        """The material subsets of one mesh, in the order they were authored."""
        binding = UsdShade.MaterialBindingAPI(obj)
        return [subset.GetPrim() for subset in binding.GetMaterialBindSubsets()]

    def move_objects_to_container(self, _objects: list[JbObject], _container: JbContainer) -> None:
        """Houdini places its objects by prim path instead of re-parenting them."""
        self.logger.warning("Houdini object move is not implemented.")

    def get_depth(self, _obj: JbData) -> int:
        """Every prim of a layer is authored in order, so there is no depth to sort by."""
        return 0
