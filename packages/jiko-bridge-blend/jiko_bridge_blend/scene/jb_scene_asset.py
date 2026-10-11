"""The asset a container or object of a scene stands for."""

import os
from typing import Optional

from jiko_bridge_client import AssetModel

from .jb_scene_objects import JbSceneObjects


class JbSceneAsset(JbSceneObjects):
    """Reading and writing the asset of a container."""

    def asset_of(self, data) -> Optional[AssetModel]:
        """The asset stored on this exact collection or object, read off its custom properties."""
        return AssetModel.from_container_fields(
            data.get("jb_pack_name", None),
            data.get("jb_asset_name", None),
            data.get("jb_asset_type", None),
            data.get("jb_vault_name", None),
        )

    def read_asset(self, data) -> Optional[AssetModel]:
        container = self.get_container_from_data(data)
        return self.asset_of(container) if container is not None else None

    def write_asset(self, container, asset, file=None) -> None:
        container["jb_pack_name"] = asset.pack_name or ""
        container["jb_asset_name"] = asset.asset_name or ""
        container["jb_asset_type"] = file.asset_type or "" if file else ""
        container["jb_vault_name"] = asset.vault_name or ""
        container["jb_file_name"] = os.path.basename(file.filepath or "") if file else ""
