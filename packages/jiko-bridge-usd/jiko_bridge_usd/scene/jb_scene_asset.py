"""The asset a container or prim of a USD scene stands for."""

from pxr import Sdf, UsdGeom

from jiko_bridge_client import AssetModel, JbSettingsABC
from pxr import Sdf, UsdGeom

from jiko_bridge_usd.jb_types import JbContainer, JbData, JbObject
from jiko_bridge_usd.scene.jb_scene_objects import JbSceneObjects


class JbSceneAsset(JbSceneObjects):
    """Reading and writing the asset of a container or of a single prim."""

    settings: JbSettingsABC

    def asset_cache_file(self, asset: AssetModel) -> str | None:
        """Cache layer path of an asset under the cache root of this scene."""
        base = self.settings.get_cache_path()
        if not (base and asset.pack_name and asset.asset_name):
            return None
        return "/".join(
            part
            for part in (
                base.rstrip("/"),
                asset.vault_name,
                asset.scene_key,
                "usd",
                f"{asset.asset_name}.usd",
            )
            if part
        )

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

    def write_asset(self, data, asset, file=None) -> None:
        fields = asset.to_dict()
        asset_type = file.asset_type if file is not None else asset.asset_type
        if asset_type:
            fields["assetType"] = asset_type
        if isinstance(data, JbObject):
            prim = data
        else:
            path = self.container_root(data)
            prim = data.GetPrimAtPath(path)
            if not prim or not prim.IsValid():
                prim = UsdGeom.Xform.Define(data, path).GetPrim()
        values = {
            key: str(fields[key]) for key in AssetModel.asset_fields if fields.get(key)
        }
        for key in AssetModel.asset_fields:
            attribute = prim.CreateAttribute(
                key, Sdf.ValueTypeNames.String, custom=True
            )
            if key in values:
                attribute.Set(values[key])
