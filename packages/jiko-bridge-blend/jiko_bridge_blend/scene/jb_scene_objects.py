import re
from typing import Generator, Optional

import bpy

from ..jb_types import JbContainer, JbData, JbMaterial, JbObject, JbSceneBase


class JbSceneObjects(JbSceneBase):
    """Object operations for Scene."""

    @property
    def _outliner(self) -> Optional[tuple[bpy.types.Area, bpy.types.Region]]:
        ctx = self.source
        if not ctx.screen:
            return None
        for area in ctx.screen.areas:
            if area.type == "OUTLINER":
                for region in area.regions:
                    if region.type == "WINDOW":
                        return area, region
        return None

    def is_container(self, obj) -> bool:
        """Whether the given collection carries the metadata of an asset container."""
        if not isinstance(obj, bpy.types.Collection):
            return False
        return self.asset_of(obj) is not None

    def is_material(self, obj) -> bool:
        return isinstance(obj, bpy.types.Material)

    def is_instance(self, obj) -> bool:
        return (
            isinstance(obj, bpy.types.Object)
            and obj.instance_type == "COLLECTION"
            and obj.instance_collection is not None
        )

    def walk(self, root) -> list[JbData]:
        if not root:
            return []

        return list(self._walk(root))

    def _walk(self, root: list[JbData]) -> Generator[JbData, None, None]:
        seen: set[JbData] = set()

        def walk_object(obj: bpy.types.Object):
            if obj in seen:
                return
            seen.add(obj)
            yield obj
            for child in obj.children:
                yield from walk_object(child)

        def walk_collection(collection: bpy.types.Collection):
            if collection in seen:
                return
            seen.add(collection)
            yield collection
            for obj in collection.objects:
                yield from walk_object(obj)
            for child_col in collection.children:
                yield from walk_collection(child_col)

        for item in root:
            if isinstance(item, bpy.types.Object):
                yield from walk_object(item)
            elif isinstance(item, bpy.types.Collection):
                yield from walk_collection(item)
            elif isinstance(item, bpy.types.Material):
                if item not in seen:
                    seen.add(item)
                    yield item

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
                            item, (bpy.types.Object, bpy.types.Collection, bpy.types.Material)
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

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        materials: set[JbMaterial] = set()
        for obj in objects:
            if isinstance(obj, bpy.types.Material):
                materials.add(obj)
                continue
            if not isinstance(obj, bpy.types.Object):
                continue
            if (data := obj.data) is None:
                continue
            materials.update(mat for mat in getattr(data, "materials", ()) if mat is not None)
        return list(materials)

    def remove_object(self, obj) -> None:
        bpy.data.objects.remove(obj, do_unlink=True)

    def rename_object(self, obj, name: str) -> None:
        obj.name = name

    def move_objects_to_container(self, objects, container) -> None:
        moved = set()
        objects = self.walk(objects)

        for obj in objects:
            if isinstance(obj, bpy.types.Object):
                if obj in moved:
                    continue
                moved.add(obj)
                for col in list(obj.users_collection):
                    col.objects.unlink(obj)
                if container not in obj.users_collection:
                    container.objects.link(obj)

    def get_children(self, obj) -> list[JbObject | JbContainer]:
        if isinstance(obj, bpy.types.Object):
            return list(obj.children)
        if isinstance(obj, bpy.types.Collection):
            return list(obj.objects) + list(obj.children)
        return []

    def get_container_roots(self) -> list[JbContainer]:
        """The containers the source scene holds under its Assets root."""
        root = bpy.data.collections.get("Assets")
        return list(root.children) if root is not None else []

    def get_parent(self, obj) -> Optional[JbObject]:
        """The parent object of a scene object; collections hold no parent here."""
        if isinstance(obj, bpy.types.Object):
            return obj.parent
        return None

    def merge_duplicates_materials(self, name: str) -> None:
        """Remap the materials Blender names 'name.001' onto 'name'."""
        material = bpy.data.materials.get(name)
        if material is None:
            return
        pattern = re.compile(r"^" + re.escape(name) + r"\.\d+$")
        duplicates = [m for m in bpy.data.materials if pattern.match(m.name)]
        for dup in duplicates:
            dup.user_remap(material)
            bpy.data.materials.remove(dup)

    def _find_layer_collection(self, layer_col, collection) -> bpy.types.LayerCollection | None:
        if layer_col.collection == collection:
            return layer_col
        for child in layer_col.children:
            result = self._find_layer_collection(child, collection)
            if result:
                return result
        return None

    def set_container_visible(self, container, visible: Optional[bool]) -> None:
        """Show or hide a collection in the viewport; None drops the solo override."""
        view_layer = self.source.view_layer
        if not view_layer:
            return
        layer_col = self._find_layer_collection(view_layer.layer_collection, container)
        if layer_col:
            layer_col.hide_viewport = visible is False
