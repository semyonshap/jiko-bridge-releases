"""USD scene objects: traversal, references, renames and object classification."""

import os
from typing import TypeGuard

from pxr import Sdf, Tf, Usd, UsdGeom

from jiko_bridge_usd.jb_types import (
    JbContainer,
    JbData,
    JbMaterial,
    JbObject,
)
from jiko_bridge_usd.scene.jb_scene_base import JbSceneBase


class JbSceneObjects(JbSceneBase):
    """USD implementation of the object operations shared by USD based DCCs."""

    @staticmethod
    def container_root(container: JbContainer) -> str:
        """The root prim of a container, which every path inside it hangs from."""
        return str(container.GetDefaultPrim().GetPath())

    def container_key(self, container: JbContainer) -> str:
        """A container is identified by the layer it is authored into."""
        return container.GetRootLayer().identifier

    def save_container(self, container: JbContainer) -> None:
        """Write every layer of one container that changed."""
        for layer in container.GetLayerStack():
            if layer.dirty and not layer.Save():
                raise RuntimeError(f"Cannot save asset layer: {layer.identifier}")

    def configure_new_scene(self, scene) -> None:
        """Apply the units and the up axis of this scene to a new layer or stage."""
        stage = scene if isinstance(scene, Usd.Stage) else Usd.Stage.Open(scene)
        UsdGeom.SetStageUpAxis(stage, getattr(UsdGeom.Tokens, self.up_axis.lower()))
        UsdGeom.SetStageMetersPerUnit(stage, self.meters_per_unit)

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

    def walk(self, root) -> list[JbData]:
        """Every prim of the given containers, materials and instances included."""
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
        """Move the spec of one prim onto a new name and keep its relationships valid."""
        name = Tf.MakeValidIdentifier(name)
        if not obj or not obj.IsValid() or obj.GetName() == name:
            return
        path = obj.GetPath()
        stage = obj.GetStage()
        layers = set(stage.GetLayerStack())
        layer = next(
            (spec.layer for spec in obj.GetPrimStack() if spec.layer in layers), None
        )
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

    def is_container(self, obj) -> TypeGuard[JbContainer]:
        return self.asset_of(obj) is not None

    def is_object(self, obj) -> TypeGuard[JbObject]:
        return isinstance(obj, JbObject)

    def is_material(self, obj) -> TypeGuard[JbMaterial]:
        return isinstance(obj, JbObject) and bool(obj) and obj.IsA("Material")

    def is_instance(self, obj) -> TypeGuard[JbObject]:
        return isinstance(obj, JbObject) and bool(obj) and obj.IsInstance()

    def instance_root(self, obj) -> JbObject | None:
        """The instance an object sits in, also when the object is a proxy of its contents."""
        if not isinstance(obj, JbObject) or not obj:
            return None
        while obj.IsInstanceProxy():
            obj = obj.GetParent()
        return obj if obj.IsInstance() else None

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        """The selected material sockets, which are the materials of the scene."""
        return [
            obj
            for obj in objects
            if isinstance(obj, JbObject) and obj and obj.IsA("Material")
        ]

    @staticmethod
    def subsets(obj: Usd.Prim) -> list[Usd.Prim]:
        """The material subsets of one mesh, in the order they were authored."""
        return [child for child in obj.GetChildren() if child.IsA("GeomSubset")]

    def get_parent(self, _obj: JbData) -> None:
        """Prims of a layer are authored flat, so an object has no parent there."""
        return
