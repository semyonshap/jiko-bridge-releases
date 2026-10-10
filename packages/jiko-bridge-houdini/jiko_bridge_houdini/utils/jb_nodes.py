"""Nodes the plugin creates in the network the artist is working in."""

import os
import re
from typing import Optional

import hou
from jiko_bridge_client import AssetModel, get_logger
from jiko_bridge_houdini.jb_utils import absolute_path
from jiko_bridge_houdini.utils.jb_utils_params import asset_cache_file, set_parms

logger = get_logger(__name__)


def network_editor_node() -> hou.Node:
    """Network the artist is working in, or the stage when it cannot hold the plugin nodes."""
    editor = hou.ui.paneTabOfType(hou.paneTabType.NetworkEditor)
    if isinstance(editor, hou.NetworkEditor):
        network = editor.pwd()
        if network is not None and is_lop_network(network):
            return network
    stage = hou.node("/stage")
    if stage is None:
        raise hou.NodeError("Houdini has no stage network to import into.")
    return stage


def is_lop_network(network: hou.Node) -> bool:
    """Whether the given network can hold the nodes the plugin creates."""
    return network.childTypeCategory() == hou.lopNodeTypeCategory()


def place_asset(network: hou.Node, cache_path: str, asset: AssetModel) -> Optional[hou.Node]:
    """Sublayer the cached asset of one asset into the given network, once."""
    if not is_lop_network(network):
        logger.warning("Asset import needs a LOP network, %s is not one.", network.path())
        return None
    if not asset.asset_name:
        logger.warning("Asset has no name to place: %s", asset.scene_key)
        return None
    filepath = asset_cache_file(cache_path, asset)
    if not filepath or not os.path.isfile(filepath):
        logger.warning("Asset cache file is missing: %s", filepath)
        return None
    key = os.path.normcase(absolute_path(filepath))
    for child in network.children():
        parm = child.parm("filepath1")
        if child.type().name() == "sublayer" and parm is not None:
            if os.path.normcase(absolute_path(parm.evalAsString())) == key:
                return child
    name = re.sub("[^0-9a-zA-Z_]", "_", asset.asset_name)
    node = network.createNode("sublayer", f"jiko_{name}")
    if not isinstance(node, hou.OpNode):
        logger.warning("Cannot create a sublayer node in %s.", network.path())
        return None
    set_parms(
        node,
        handlemissingfiles="warn",
        num_files=1,
        filepath1=filepath,
    )
    return node
