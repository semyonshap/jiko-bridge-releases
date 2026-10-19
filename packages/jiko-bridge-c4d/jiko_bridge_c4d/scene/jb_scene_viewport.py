from typing import Optional

import c4d
from jiko_bridge_c4d.jb_types import JbMaterial, JbObject, JbSceneBase

# Renderer the viewport capture goes through.
VIEW_CAPTURE_RENDERER = 300001061


class JbSceneViewport(JbSceneBase):
    """Selection and view operations for the active document."""

    capture_renderer = VIEW_CAPTURE_RENDERER

    def get_selection(self) -> list[JbObject | JbMaterial]:
        result = []
        materials = self.source.GetActiveMaterials()
        if materials:
            result.extend(materials)
        objects = self.source.GetActiveObjects(c4d.GETACTIVEOBJECTFLAGS_0)
        if objects:
            result.extend(objects)

        return result

    def clear_selection(self) -> None:
        """Drop the selection of the document."""
        self.source.SetActiveObject(None, c4d.SELECTION_NEW)

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows."""
        c4d.CallCommand(12288)

    def capture_viewport(self) -> Optional[str]:
        """Save the current view of the document as a square image with a transparent background."""
        size = self.capture_size
        render_data = c4d.documents.RenderData()
        render_data[c4d.RDATA_XRES] = size
        render_data[c4d.RDATA_YRES] = size
        render_data[c4d.RDATA_FILMASPECT] = 1.0
        render_data[c4d.RDATA_PIXELASPECT] = 1.0
        render_data[c4d.RDATA_RENDERENGINE] = self.capture_renderer
        render_data[c4d.RDATA_ALPHACHANNEL] = True

        bitmap = c4d.bitmaps.MultipassBitmap(size, size, c4d.COLORMODE_ARGB)
        if bitmap.AddChannel(c4d.CHANNEL_ALPHA, c4d.INITBITMAPFLAGS_0) is None:
            self.logger.warning("Cannot capture the viewport without an alpha channel")
            return None

        result = c4d.documents.RenderDocument(
            self.source, render_data.GetData(), bitmap, c4d.RENDERFLAGS_NODOCUMENTCLONE
        )
        if result != c4d.RENDERRESULT_OK:
            self.logger.warning("Cannot capture the viewport, the render failed")
            return None

        path = self.settings.get_cache_file("png", self.capture_prefix)
        saved = bitmap.Save(path, c4d.FILTER_PNG, c4d.BaseContainer(), c4d.SAVEBIT_ALPHA)
        if saved != c4d.IMAGERESULT_OK:
            self.logger.warning("Cannot save the viewport capture to %s", path)
            return None

        return path
