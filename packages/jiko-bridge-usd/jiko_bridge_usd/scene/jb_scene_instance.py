"""USD instances of asset containers."""

from typing import Optional

from jiko_bridge_usd.jb_types import JbObject
from jiko_bridge_usd.scene.jb_scene_container import JbSceneContainer
from pxr import Gf, Usd, UsdGeom


class JbSceneInstance(JbSceneContainer):
    """USD implementation of instance operations."""

    def instances_path(self, root: str) -> str:
        """Where a container keeps the instances of its placeholders."""
        return f"{root}/instances"

    def instance_path(self, root: str, name: str) -> str:
        """Where one instance prim lives inside a container."""
        return f"{self.instances_path(root)}/{name}"

    def placeholder_transform(self, prim: Usd.Prim, time: Usd.TimeCode) -> list[float]:
        """Placement of a placeholder: its transform matrix, else its local xform."""
        attribute = prim.GetAttribute("primvars:jiko_transform")
        value = attribute.Get(time) if attribute else None
        if value is not None:
            matrix = value if isinstance(value, Gf.Matrix4d) else Gf.Matrix4d(*value)
            found = [float(matrix[row, column]) for row in range(4) for column in range(4)]
            if any(found):
                return found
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

        marker = obj.GetAttribute("primvars:jiko_placeholder")
        if marker:
            add(str(marker.Get(time) or ""))
        add(obj.GetName())
        return names

    def create_instance(self, container, asset, parent=None, source=None) -> Optional[JbObject]:
        """An instance of an asset container, authored at once into its parent."""
        if parent is None or not source:
            return None
        root = self.container_root(parent)
        location = str(source.GetPath())[len(self.geometry_path(root)) :]
        prim_name = self.instance_name(asset, location)
        UsdGeom.Scope.Define(parent, self.instances_path(root))
        instance = UsdGeom.Xform.Define(parent, self.instance_path(root, prim_name)).GetPrim()
        instance.SetInstanceable(True)
        matrix = self.placeholder_transform(source, Usd.TimeCode.Default())
        UsdGeom.Xformable(instance).MakeMatrixXform().Set(Gf.Matrix4d(*matrix))
        instance.GetReferences().AddReference(
            self.container_key(container), self.container_root(container)
        )
        return instance

    def replace_instances_with_placeholders(self, objects, source):
        """Placeholder authoring is not implemented for a USD scene yet."""
        self.logger.warning("Placeholder export is not implemented.")

    def create_placeholder(self, asset_model, transform, source):
        """Placeholder authoring is not implemented for a USD scene yet."""
        self.logger.warning("Placeholder export is not implemented.")
