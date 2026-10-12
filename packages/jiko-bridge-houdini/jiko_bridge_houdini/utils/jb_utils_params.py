import os
from typing import Optional

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_utils import absolute_path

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


def cache_key(path: str) -> str:
    """Cache path a layer parameter points at, comparable between nodes."""
    return os.path.normcase(absolute_path(path or ""))


def layer_index(node: hou.OpNode, key: str) -> Optional[int]:
    """Instance index of the sublayer entry of a node whose filepath matches the key."""
    count = node.parm("num_files")
    if count is None:
        return None
    for index in range(1, int(count.eval()) + 1):
        parm = node.parm(f"filepath{index}")
        if parm is not None and cache_key(str(parm.eval())) == key:
            return index
    return None


def set_layer_enabled(node: hou.OpNode, index: int, enabled: bool) -> None:
    """Turn the Enable toggle of one sublayer entry of a node on or off."""
    parm = node.parm(f"enable{index}")
    if parm is not None:
        parm.set(enabled)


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
