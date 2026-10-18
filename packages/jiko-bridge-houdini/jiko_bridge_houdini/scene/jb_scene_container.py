"""Houdini asset containers: sublayer node bindings."""

from jiko_bridge_houdini.scene.jb_scene_objects import JbSceneObjects
from jiko_bridge_houdini.utils.jb_utils_params import (
    cache_key,
    layer_index,
    set_layer_enabled,
)


class JbSceneContainer(JbSceneObjects):
    def clear_container(self, container) -> None:
        """Disable the layer of a container on the scene node before the layer is rewritten."""
        target = cache_key(self.container_key(container))
        index = layer_index(self.source, target) if target else None
        if index is not None:
            set_layer_enabled(self.source, index, False)
        layer = container.GetRootLayer()
        layer.Clear()
        self.usd_scene.set_layer_metrics(layer)

    def attach_container(self, container) -> None:
        """Sublayer one container into the scene node, or turn its entry back on."""
        count = self.source.parm("num_files")
        if count is None:
            return
        path = self.container_key(container)
        index = layer_index(self.source, cache_key(path))
        if index is not None:
            set_layer_enabled(self.source, index, True)
            return
        asset = self.asset_of(container)
        authored = self.usd_scene.asset_cache_file(asset) if asset else None
        count.insertMultiParmInstance(count.evalAsInt())
        parm = self.source.parm(f"filepath{count.evalAsInt()}")
        if parm is not None:
            parm.set(authored or path)
