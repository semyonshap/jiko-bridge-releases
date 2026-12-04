
import c4d
<<<<<<< Updated upstream
from jiko_bridge_client import AssetModel
=======
>>>>>>> Stashed changes

from jiko_bridge_c4d.jb_types import JbContainer
from jiko_bridge_c4d.scene.jb_scene_asset import JbSceneAsset


class JbSceneContainer(JbSceneAsset):
    """Container and asset management: null objects, user data, collections."""

    def get_container(self, asset: AssetModel) -> JbContainer | None:
        """The container null of an asset, once it already holds its model."""
        container = self.source.SearchObject(self.container_name(asset))
        if container is None or not container.GetChildren():
            return None
        return container

    def create_container(self, asset: AssetModel, file=None) -> JbContainer:
        """The container null of an asset, created under the protected Assets root."""
        root = self._ensure_collection("Assets")
        self._set_protection_tag(root)

        container = self._ensure_collection(self.container_name(asset), parent=root)
        self._set_protection_tag(container)
        self.write_asset(container, asset, file)
        return container

    def _ensure_collection(self, name: str, parent=None) -> JbContainer:
        """The null object of the given name, created under the parent when absent."""
        doc = self.source
        obj = doc.SearchObject(name)
        if obj is None:
            obj = c4d.BaseObject(c4d.Onull)
            if parent is not None:
                obj.InsertUnder(parent)
            else:
                doc.InsertObject(obj)

        obj.SetName(name)
        obj[c4d.ID_BASELIST_ICON_FILE] = "12499"
        obj[c4d.ID_BASELIST_ICON_COLORIZE_MODE] = (
            c4d.ID_BASELIST_ICON_COLORIZE_MODE_CUSTOM
        )
        obj[c4d.ID_BASELIST_ICON_COLOR] = c4d.Vector(0.071, 0.949, 0.85)

        return obj

    def get_container_from_data(self, data) -> JbContainer | None:
        if self.is_container(data):
            return data
        if not isinstance(data, c4d.BaseObject):
            return None
        if self.is_instance(data):
            linked = data[c4d.INSTANCEOBJECT_LINK]
            if linked is not None and linked.IsAlive() and self.is_container(linked):
                return linked
        parent = data.GetUp()
        while parent is not None:
            if self.is_container(parent):
                return parent
            parent = parent.GetUp()
        return None

    def cleanup_container(self, container) -> None:
        count = 0
        objects = self.walk(container.GetChildren())
        for obj in objects:
            if obj.GetType() == c4d.Onull and len(obj.GetChildren()) == 0:
                count += 1
                obj.Remove()

            elif obj.GetType() == c4d.Oalembicgenerator and len(obj.GetChildren()) == 0:
                has_geometry = obj[c4d.ALEMBIC_UPDATE_GEOMETRY]

                if not has_geometry:
                    count += 1
                    obj.Remove()

        if count > 0:
            self.logger.debug("Cleanup empty nulls: %s", count)

        c4d.CallCommand(12168)

    def clear_container(self, container) -> None:
        """Unified API: remove all children from asset null."""
        for child in container.GetChildren():
            child.Remove()

    def prepare_material(self, material, asset) -> None:
        """Name the material after its asset, so the import reuses it."""
        if not AssetModel.from_string(material.GetName()):
            self.rename_object(material, asset.scene_key)
