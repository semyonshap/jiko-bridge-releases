from typing import Any, Optional

import hou
from jiko_bridge_client import AssetFile, AssetModel
from jiko_bridge_houdini.jb_utils import absolute_path


def node_assets(node: hou.OpNode) -> list[AssetModel]:
    """Every asset entry of the node, in parameter order."""
    count = node.parm("num_assets")
    entries = count.multiParmInstancesAsData() if count is not None else []
    return [asset for asset in map(_asset, entries) if asset.pack_name and asset.asset_name]


def _asset(entry: dict[str, Any]) -> AssetModel:
    """Asset one entry of the asset list describes."""
    return AssetModel(
        vault_name=entry.get("vault_name#") or None,
        pack_name=entry.get("pack_name#") or None,
        asset_name=entry.get("asset_name#") or None,
        files=[
            AssetFile(
                filepath=item.get("filepath#_#") or None,
                asset_type=item.get("asset_type#_#") or None,
                bridge_type=item.get("bridge_type#_#") or None,
            )
            for item in entry.get("num_files#", [])
        ],
    )


def _asset_data(asset: AssetModel) -> dict[str, Any]:
    """Entry of the asset list that stores an asset."""
    return {
        "vault_name#": asset.vault_name or "",
        "pack_name#": asset.pack_name or "",
        "asset_name#": asset.asset_name or "",
        "num_files#": [
            {
                "filepath#_#": file.filepath or "",
                "asset_type#_#": file.asset_type or "",
                "bridge_type#_#": file.bridge_type or "",
            }
            for file in asset.files
        ],
    }


CACHE_VARIABLE = "JIKO_BRIDGE_CACHE"


def cache_root(cache_path: str) -> str:
    """Cache root for authored paths: the plugin variable when it points at the same directory."""
    variable = hou.getenv(CACHE_VARIABLE)
    if not variable:
        return cache_path
    reference = f"${CACHE_VARIABLE}"

    authored = reference if absolute_path(reference) == absolute_path(variable) else variable
    if absolute_path(authored) == absolute_path(cache_path):
        return authored
    return cache_path


def asset_cache_file(cache_path: str, asset: AssetModel, expand: bool = True) -> Optional[str]:
    """Cache layer path of an asset; `expand` turns Houdini variables into real paths."""
    if not (asset.pack_name and asset.asset_name):
        return None
    base = absolute_path(cache_path) if expand else cache_path
    if not base:
        return None
    name = asset.scene_key
    return "/".join(
        part
        for part in (base.rstrip("/"), asset.vault_name, name, "usd", f"{asset.asset_name}.usd")
        if part
    )


def add_asset(node: hou.OpNode, asset: AssetModel) -> None:
    """Add the asset the Bridge returned to the asset list of the node."""
    count = node.parm("num_assets")
    if count is None:
        raise hou.NodeError("The asset parameter is missing. Rebuild the HDA.")
    assets = [*node_assets(node), asset]
    count.setMultiParmInstancesFromData([_asset_data(item) for item in assets])


def set_parms(node: hou.OpNode, **values) -> None:
    """Set the parameters of a node that it actually has, dropping their expressions."""
    for name, value in values.items():
        parms = node.parmTuple(name)
        if not parms:
            continue
        for parm in parms:
            parm.deleteAllKeyframes()
        if len(parms) > 1:
            parms.set(value)
        else:
            parms[0].set(value)
