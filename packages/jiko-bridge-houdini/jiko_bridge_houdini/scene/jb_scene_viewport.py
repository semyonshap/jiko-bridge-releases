"""Houdini viewport: selection, framing and the viewport capture."""

from pathlib import Path
from typing import Optional

import hdefereval
import hou
from jiko_bridge_houdini.jb_types import JbData
from jiko_bridge_houdini.scene.jb_scene_base import JbSceneBase


class JbSceneViewport(JbSceneBase):
    """Houdini implementation of the selection and view operations."""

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

    def clear_selection(self) -> None:
        """Drop the scene graph selection of the viewer."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            viewer.setCurrentSceneGraphSelection(())

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if isinstance(viewer, hou.SceneViewer):
            hdefereval.executeDeferred(lambda: viewer.curViewport().frameAll())

    def capture_viewport(self) -> Optional[str]:
        """Save what the current view of the viewport shows to a temporary image file."""
        viewer = hou.ui.paneTabOfType(hou.paneTabType.SceneViewer)
        if not isinstance(viewer, hou.SceneViewer):
            self.logger.warning("Cannot capture the viewport without a scene viewer")
            return None

        path = self.settings.get_cache_file("png", self.capture_prefix)
        viewport = viewer.curViewport()
        settings = viewer.flipbookSettings().stash()
        settings.output(path)
        settings.outputToMPlay(False)
        settings.appendFramesToCurrent(False)
        settings.useResolution(True)
        settings.resolution((self.capture_size, self.capture_size))
        settings.outputZoom(100)
        settings.useSheetSize(False)
        settings.cropOutMaskOverlay(True)
        settings.visibleTypes(hou.flipbookObjectType.GeoOnly)
        settings.frameRange((hou.frame(), hou.frame()))
        settings.antialias(hou.flipbookAntialias.HighQuality)
        settings.beautyPassOnly(True)

        selection = viewer.currentSceneGraphSelection()
        viewer.setCurrentSceneGraphSelection(())
        try:
            viewer.flipbook(viewport, settings)
        finally:
            viewer.setCurrentSceneGraphSelection(selection)

        if not Path(path).is_file():
            self.logger.warning("Cannot save the viewport capture to %s", path)
            return None

        return path
