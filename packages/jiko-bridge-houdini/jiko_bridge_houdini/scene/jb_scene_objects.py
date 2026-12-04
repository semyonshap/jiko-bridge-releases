"""Houdini scene objects: container roots, their visibility and parents."""

import hou

from jiko_bridge_houdini.jb_types import JbContainer, JbData, JbObject
from jiko_bridge_houdini.scene.jb_scene_viewport import JbSceneViewport


class JbSceneObjects(JbSceneViewport):
    """Houdini implementation of objects operations."""

    def set_container_visible(
        self, container: JbContainer, visible: bool | None
    ) -> None:
        """Show, hide or release one container in the viewport, without writing its layer."""
        node = self.source
        network = node.parent()
        if not isinstance(network, hou.LopNetwork):
            return
        root = self.usd_scene.container_root(container)
        with network.viewportOverrides(node) as overrides:
            if visible is None:
                overrides.clear(from_prim=root)
            else:
                overrides.setVisible(node.selectionRule(pattern=root), visible)

    def get_container_roots(self) -> list[JbContainer]:
        """Every container the scene node holds at its root."""
        stage = self.source.stage()
        if stage is None:
            return []
        containers: list[JbContainer] = []
        for prim in stage.GetPseudoRoot().GetChildren():
            container = self.get_container_from_data(prim)
            if container is not None:
                containers.append(container)
        return containers

    def move_objects_to_container(
        self, _objects: list[JbObject], _container: JbContainer
    ) -> None:
        """Houdini places its objects by prim path instead of re-parenting them."""
        self.logger.warning("Houdini object move is not implemented.")

    def get_parent(self, _obj: JbData) -> None:
        """Prims of a layer are authored flat, so an object has no parent there."""
        return
