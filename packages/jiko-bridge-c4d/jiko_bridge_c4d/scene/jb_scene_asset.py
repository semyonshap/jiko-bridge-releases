"""The asset a container or object of a scene stands for."""

import os
from typing import Optional

import c4d
from jiko_bridge_c4d.scene.jb_scene_objects import JbSceneObjects
from jiko_bridge_client import AssetModel


class JbSceneAsset(JbSceneObjects):
    """Reading and writing the asset of a container."""

    def asset_of(self, data) -> Optional[AssetModel]:
        """The asset stored on this exact container or object, read off its user data."""
        fields: dict = {}

        for key, bc in data.GetUserDataContainer() or []:
            name = bc[c4d.DESC_NAME]
            fields[name] = (data[key] or None) if name == "assetType" else data[key]

        return AssetModel.from_container_fields(
            fields.get("packName"),
            fields.get("assetName"),
            fields.get("assetType"),
            fields.get("vaultName"),
        )

    def read_asset(self, data) -> Optional[AssetModel]:
        container = self.get_container_from_data(data)
        return self.asset_of(container) if container is not None else None

    def write_asset(self, container, asset, file=None) -> None:
        self._set_user_data(container, "vaultName", asset.vault_name)
        self._set_user_data(container, "packName", asset.pack_name)
        self._set_user_data(container, "assetName", asset.asset_name)
        if file:
            self._set_user_data(container, "assetType", file.asset_type)
            self._set_user_data(container, "fileName", os.path.basename(file.filepath or ""))
