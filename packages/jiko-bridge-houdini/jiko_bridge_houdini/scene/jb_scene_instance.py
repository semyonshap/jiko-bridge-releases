from typing import Any, Optional

from jiko_bridge_houdini.jb_types import INSTANCES_PRIM, PLACEHOLDER_TRANSFORM, JbObject
from jiko_bridge_houdini.scene.jb_scene_container import JbSceneContainer
from pxr import Gf, Usd, UsdGeom

FBX_TRANSLATION = "primvars:fbx_translation"
FBX_ROTATION = "primvars:fbx_rotation"
FBX_SCALE = "primvars:fbx_scale"
TRANSFORM_PRIMVAR = f"primvars:{PLACEHOLDER_TRANSFORM}"
VECTOR_TYPES = (Gf.Vec2f, Gf.Vec3f, Gf.Vec4f, Gf.Vec2d, Gf.Vec3d, Gf.Vec4d)


class JbSceneInstance(JbSceneContainer):
    """Houdini implementation of instance operations."""

    def instances_path(self, root: str) -> str:
        """Where a container keeps the instances of its placeholders."""
        return f"{root}/{INSTANCES_PRIM}"

    def instance_path(self, root: str, name: str) -> str:
        """Where one instance prim lives inside a container."""
        return f"{self.instances_path(root)}/{name}"

    def _primvar(self, prim: Usd.Prim, name: str, time: Usd.TimeCode) -> Any:
        """One value of a primvar the FBX conversion wrote: a vector or a vector array."""
        attribute = prim.GetAttribute(name)
        if not attribute:
            return None
        value = attribute.Get(time)
        if value is None or isinstance(value, VECTOR_TYPES + (float, int, str)):
            return value
        values = list(value)
        return values[0] if values else None

    def placeholder_transform(self, prim: Usd.Prim, time: Usd.TimeCode) -> list[float]:
        """Placement of a placeholder: its transform matrix, else its local xform."""
        attribute = prim.GetAttribute(TRANSFORM_PRIMVAR)
        value = attribute.Get(time) if attribute else None
        if value is not None:
            rows = value if isinstance(value, Gf.Matrix4d) else (value,)
            return [float(item) for row in rows for item in row]
        matrix = UsdGeom.XformCache(time).GetLocalToWorldTransform(prim)
        return [float(matrix[row, column]) for row in range(4) for column in range(4)]

    def get_names_from_placeholder(self, obj) -> list[str]:
        """The asset names a placeholder asks for; a container asks for nothing."""
        if not isinstance(obj, Usd.Prim) or not obj.IsA("Mesh"):
            return []
        time = Usd.TimeCode.Default()
        points = UsdGeom.Mesh(obj).GetPointsAttr().Get(time)
        if points is None or len(points) != 4:
            return []
        names: list[str] = []

        def add(value: str) -> None:
            name = value.rsplit("/", 1)[-1]
            if name and name not in names:
                names.append(name)

        for subset in self._subsets(obj):
            add(subset.GetName())
        add(obj.GetName())
        return names

    def create_instance(self, container, asset, parent=None, source=None) -> Optional[JbObject]:
        """An instance of an asset container, authored at once into its parent."""
        if parent is None or not source:
            return None
        root = self.container_root(parent)
        location = str(source.GetPath())[len(self.geometry_path(root)) :]
        prim_name = self.instance_name(asset, location)
        instance = UsdGeom.Xform.Define(parent, self.instance_path(root, prim_name)).GetPrim()
        instance.SetInstanceable(False)
        matrix = self.placeholder_transform(source, Usd.TimeCode.Default())
        UsdGeom.Xformable(instance).MakeMatrixXform().Set(Gf.Matrix4d(*matrix))
        instance.GetReferences().AddReference(
            self.container_key(container), self.container_root(container)
        )
        return instance

    def replace_instances_with_placeholders(self, objects, source):
        """Houdini has no placeholder authoring in this direction yet."""
        self.logger.warning("Houdini placeholder export is not implemented.")

    def create_placeholder(self, asset_model, transform, source):
        """Houdini has no placeholder authoring in this direction yet."""
        self.logger.warning("Houdini placeholder export is not implemented.")
