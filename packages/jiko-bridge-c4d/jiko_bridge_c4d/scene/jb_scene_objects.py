import re
from typing import Optional

import c4d
from jiko_bridge_c4d.jb_types import JbContainer, JbData, JbMaterial, JbObject, JbSceneBase

# Visible states of a Cinema 4D object: shown, hidden, or whatever its parent gives it.
VISIBLE_ON = 0
VISIBLE_OFF = 1
VISIBLE_DEFAULT = 2


class JbSceneObjects(JbSceneBase):
    """Traversal and querying of Cinema 4D object hierarchies."""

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

    def is_container(self, obj) -> bool:
        if not isinstance(obj, c4d.BaseObject):
            return False
        return self.asset_of(obj) is not None

    def is_material(self, obj) -> bool:
        return isinstance(obj, c4d.BaseMaterial)

    def is_instance(self, obj) -> bool:
        return isinstance(obj, c4d.BaseObject) and obj.CheckType(c4d.Oinstance)

    def walk(self, root) -> list[JbData]:
        if not root:
            return []
        return list(self._walk(root))

    def _walk(self, root: list[JbData]):
        if root is None:
            return

        def walk_objects(obj):
            yield obj
            child = obj.GetDown()
            while child:
                yield from walk_objects(child)
                child = child.GetNext()

        for item in root:
            if isinstance(item, c4d.BaseObject):
                yield from walk_objects(item)
            elif isinstance(item, c4d.BaseMaterial):
                yield item

    def get_materials_from_objects(self, objects) -> list[JbMaterial]:
        materials = []

        for obj in objects:
            if isinstance(obj, c4d.BaseMaterial):
                materials.append(obj)
                continue

            if not obj.IsInstanceOf(c4d.Opolygon):
                continue

            for tag in obj.GetTags():
                if not tag.CheckType(c4d.Ttexture):
                    continue

                material = tag[c4d.TEXTURETAG_MATERIAL]
                if material:
                    materials.append(material)

        return materials

    def get_children(self, obj) -> list[JbObject]:
        return obj.GetChildren() or []

    def get_container_roots(self) -> list[JbContainer]:
        """The containers the source document holds under its Assets root."""
        root = self.source.SearchObject("Assets")
        return root.GetChildren() if root is not None else []

    def remove_object(self, obj) -> None:
        obj.Remove()

    def rename_object(self, obj, name: str) -> None:
        obj.SetName(name)

    def move_objects_to_container(self, objects, container) -> None:
        """Unified API: re-parents objects under asset null."""
        for obj in objects:
            obj.Remove()
            obj.InsertUnder(container)

    def get_parent(self, obj) -> Optional[c4d.BaseObject]:
        """The parent object of a scene object, or None when it sits at the root."""
        return obj.GetUp()

    def _set_protection_tag(self, obj: c4d.BaseObject) -> None:
        if obj is None:
            return

        if obj.GetTags() is not None:
            for tag in obj.GetTags():
                try:
                    if tag.GetType() == c4d.Tprotection:
                        tag[c4d.PROTECTION_ALLOW_DUPLICATION] = True
                        return
                except (AttributeError, TypeError):
                    continue

        try:
            protection_tag = c4d.BaseTag(c4d.Tprotection)
            if protection_tag is not None:
                protection_tag[c4d.PROTECTION_ALLOW_DUPLICATION] = True
                obj.InsertTag(protection_tag)
        except (AttributeError, TypeError):
            pass

    def _set_user_data(
        self,
        obj: c4d.BaseObject,
        name: str,
        value: str | None,
    ) -> None:
        if value is None:
            value = ""

        for key, bc in obj.GetUserDataContainer() or []:
            if bc[c4d.DESC_NAME] == name:
                obj[key] = value
                return

        bc = c4d.GetCustomDatatypeDefault(c4d.DTYPE_STRING)
        bc[c4d.DESC_NAME] = name
        bc[c4d.DESC_SHORT_NAME] = name
        bc[c4d.DESC_DEFAULT] = value

        element = obj.AddUserData(bc)
        if element is not None:
            obj[element] = value

    def set_container_visible(self, container: c4d.BaseObject, visible: Optional[bool]) -> None:
        """Show a container of the solo, or hand the container back to the Assets root default."""
        mode = VISIBLE_ON if visible else VISIBLE_DEFAULT
        container[c4d.ID_BASEOBJECT_VISIBILITY_EDITOR] = mode
        container[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] = mode

    def set_visible(self, obj: c4d.BaseObject, visible: Optional[bool]) -> None:
        """Show or hide one object of the document; None hands it back to its parent."""
        mode = VISIBLE_DEFAULT if visible is None else (VISIBLE_ON if visible else VISIBLE_OFF)
        obj[c4d.ID_BASEOBJECT_VISIBILITY_EDITOR] = mode
        obj[c4d.ID_BASEOBJECT_VISIBILITY_RENDER] = mode

    def merge_duplicates_materials(self, name: str) -> None:
        """Remap the materials Cinema 4D names 'name.1' onto 'name'."""
        material = self._find_material(name)
        if material is None:
            return

        pattern = re.compile(r"^" + re.escape(name) + r"\.\d+$")

        duplicates = set()
        mat = self.source.GetFirstMaterial()
        while mat:
            if pattern.match(mat.GetName()):
                duplicates.add(mat)
            mat = mat.GetNext()

        if not duplicates:
            return

        for obj in self.walk(self.source.GetObjects()):
            tag = obj.GetFirstTag()
            while tag:
                if tag.GetType() == c4d.Ttexture:
                    if tag[c4d.TEXTURETAG_MATERIAL] in duplicates:
                        tag[c4d.TEXTURETAG_MATERIAL] = material
                tag = tag.GetNext()

        for dup in duplicates:
            dup.Remove()

    def _find_material(self, name: str) -> Optional[c4d.BaseMaterial]:
        """The material of the scene under the given name, if it has one."""
        material = self.source.GetFirstMaterial()
        while material:
            if material.GetName() == name:
                return material
            material = material.GetNext()
        return None
