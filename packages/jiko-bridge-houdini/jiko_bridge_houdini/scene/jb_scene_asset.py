"""The asset a container or prim of a scene stands for."""

from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_types import (
    JbContainer,
    JbData,
    JbObject,
)
from jiko_bridge_houdini.scene.jb_scene_objects import JbSceneObjects
from pxr import Sdf, Usd, UsdGeom


class JbSceneAsset(JbSceneObjects):
    """Reading and writing the asset of a container."""

    def asset_of(self, data: JbData) -> AssetModel | None:
        """The asset stored on this exact scene data, read off the prim it stands for."""
        if isinstance(data, JbContainer):
            prim = data.GetPrimAtPath(self.container_root(data))
        elif isinstance(data, JbObject) and data:
            prim = data
        else:
            return None
        if not prim:
            return None
        fields: dict[str, str] = {}
        for key in AssetModel.asset_fields:
            attribute = prim.GetAttribute(key)
            value = attribute.Get() if attribute else None
            if value:
                fields[key] = str(value)
        return AssetModel.from_container_fields(
            fields.get("packName"),
            fields.get("assetName"),
            fields.get("assetType"),
            fields.get("vaultName"),
        )

    def read_asset(self, data: JbData) -> AssetModel | None:
        if isinstance(data, JbContainer):
            return self.asset_of(data)
        if not isinstance(data, JbObject) or not data:
            return None
        instance = self.instance_root(data)
        if instance is not None:
            return self.asset_of(instance)
        stage = data.GetStage()
        root = str(data.GetPath()).strip("/").split("/", maxsplit=1)[0]
        prim = stage.GetPrimAtPath(f"/{root}") if stage and root else None
        return self.asset_of(prim) if prim else None

    def write_asset(self, container, asset, file=None) -> None:
        fields = asset.to_dict()
        asset_type = file.asset_type if file is not None else asset.active_type
        if asset_type:
            fields["assetType"] = asset_type
        path = self.container_root(container)
        prim = container.GetPrimAtPath(path)
        if not prim or not prim.IsValid():
            prim = UsdGeom.Xform.Define(container, path).GetPrim()
        values = {key: str(fields[key]) for key in AssetModel.asset_fields if fields.get(key)}
        if values:
            Usd.ModelAPI(prim).SetKind("component")
        for key in AssetModel.asset_fields:
            attribute = prim.CreateAttribute(key, Sdf.ValueTypeNames.String, custom=True)
            if key in values:
                attribute.Set(values[key])
