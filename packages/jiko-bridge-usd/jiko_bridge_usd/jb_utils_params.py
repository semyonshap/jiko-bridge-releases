"""Small path helpers of the USD scene layer."""

from typing import Optional

from jiko_bridge_client import AssetModel


def asset_cache_file(cache_path: str, asset: AssetModel) -> Optional[str]:
    """Cache layer path of an asset under an already expanded cache root."""
    if not (cache_path and asset.pack_name and asset.asset_name):
        return None
    return "/".join(
        part
        for part in (
            cache_path.rstrip("/"),
            asset.vault_name,
            asset.scene_key,
            "usd",
            f"{asset.asset_name}.usd",
        )
        if part
    )
