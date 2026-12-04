"""Houdini node utilities the plugin builds on."""

from typing import cast

import hou

from jiko_bridge_houdini.utils.jb_utils_params import set_parms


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


def get_sublayer_node() -> hou.LopNode:
    """The sublayer node the plugin works in, created when the network holds none.

    A sublayer node is the local scene of the plugin: a project of its own, independent
    of the others, which assets are imported into and soloed from.
    """
    network = network_editor_node()
    nodes = [node for node in network.children() if node.type().name() == "sublayer"]
    node = next(
        (node for node in nodes if node.isSelected()), nodes[0] if nodes else None
    )
    if node is not None:
        return cast(hou.LopNode, node)
    created = cast(hou.LopNode, network.createNode("sublayer", "jiko_scene"))
    set_parms(created, handlemissingfiles="warn", num_files=0)
    return created
