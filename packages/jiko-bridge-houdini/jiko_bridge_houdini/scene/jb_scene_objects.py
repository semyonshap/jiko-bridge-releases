"""Houdini scene objects: viewport, selection and the stage container roots."""

import hdefereval
import hou
from jiko_bridge_houdini.jb_types import JbContainer, JbData, JbObject
from jiko_bridge_houdini.scene.jb_scene_base import JbSceneBase


class JbSceneObjects(JbSceneBase):
    """Houdini implementation of objects operations."""

    def set_container_visible(self, container: JbContainer, visible: bool | None) -> None:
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

    def get_selection(self) -> list[JbData]:
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if not isinstance(viewer, hou.SceneViewer) or not viewer.isViewingSceneGraph():
            return []
        stage = viewer.stage()
        return [
            prim
            for path in viewer.currentSceneGraphSelection()
            if path and (prim := stage.GetPrimAtPath(path)) and prim.IsValid()
        ]

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            hdefereval.executeDeferred(lambda: viewer.curViewport().frameAll())

    def clear_selection(self) -> None:
        """Drop the scene graph selection of the viewer."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            viewer.setCurrentSceneGraphSelection(())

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

    def move_objects_to_container(self, _objects: list[JbObject], _container: JbContainer) -> None:
        """Houdini places its objects by prim path instead of re-parenting them."""
        self.logger.warning("Houdini object move is not implemented.")

    def get_parent(self, _obj: JbData) -> None:
        """Prims of a layer are authored flat, so an object has no parent there."""
        return None
