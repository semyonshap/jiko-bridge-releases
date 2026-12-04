from pathlib import Path
from typing import cast

import bpy

from jiko_bridge_blend.jb_types import JbData, JbSceneBase


class JbSceneViewport(JbSceneBase):
    """Selection and view operations for the active scene."""

    def _find_region(
        self, area_type: str
    ) -> tuple[bpy.types.Area, bpy.types.Region] | None:
        ctx = self.source
        if not ctx.screen:
            return None
        for area in ctx.screen.areas:
            if area.type == area_type:
                for region in area.regions:
                    if region.type == "WINDOW":
                        return area, region
        return None

    @property
    def _outliner(self) -> tuple[bpy.types.Area, bpy.types.Region] | None:
        return self._find_region("OUTLINER")

    @property
    def _view_region(self) -> tuple[bpy.types.Area, bpy.types.Region] | None:
        return self._find_region("VIEW_3D")

    def clear_selection(self) -> None:
        """Drop the selected objects and the active object of the view layer."""
        view_layer = self.source.view_layer
        if not view_layer:
            return
        for obj in list(view_layer.objects.selected):
            obj.select_set(False)
        view_layer.objects.active = None

    def get_selection(self) -> list[JbData]:
        ctx = self.source
        data: list[JbData] = []

        outliner = self._outliner
        if outliner:
            area, region = outliner
            with ctx.temp_override(area=area, region=region):
                selected = ctx.selected_ids
                if selected:
                    for item in selected:
                        if isinstance(
                            item,
                            (
                                bpy.types.Object,
                                bpy.types.Collection,
                                bpy.types.Material,
                            ),
                        ):
                            data.append(item)

        if not data:
            if not (view_layer := ctx.view_layer):
                return []
            if view_layer.objects:
                data = list(view_layer.objects.selected)
            if (
                not data
                and (active_layer := view_layer.active_layer_collection)
                and (collection := active_layer.collection)
            ):
                data = [collection]

        return data

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows."""
        bpy.ops.view3d.view_all()

    def capture_viewport(self) -> str | None:
        """Save what the current view of the scene shows to a temporary image file."""
        scene = self.source.scene
        view = self._view_region
        if scene is None or view is None:
            self.logger.warning("Cannot capture the viewport without a 3D view")
            return None

        area, region = view
        path = self.settings.get_cache_file("png", self.capture_prefix)
        render = cast(bpy.types.RenderSettings, scene.render)
        image = render.image_settings
        filepath = render.filepath
        width = render.resolution_x
        height = render.resolution_y
        percentage = render.resolution_percentage
        transparent = render.film_transparent
        file_format = image.file_format
        color_mode = image.color_mode

        render.filepath = path
        render.resolution_x = self.capture_size
        render.resolution_y = self.capture_size
        render.resolution_percentage = 100
        render.film_transparent = True
        image.file_format = "PNG"
        image.color_mode = "RGBA"

        try:
            with bpy.context.temp_override(area=area, region=region):
                bpy.ops.render.opengl(write_still=True, view_context=True)
        except RuntimeError:
            self.logger.warning("Cannot capture the viewport")
            return None
        finally:
            render.filepath = filepath
            render.resolution_x = width
            render.resolution_y = height
            render.resolution_percentage = percentage
            render.film_transparent = transparent
            image.file_format = file_format
            image.color_mode = color_mode

        if not Path(path).is_file():
            self.logger.warning("Cannot save the viewport capture to %s", path)
            return None

        return path
