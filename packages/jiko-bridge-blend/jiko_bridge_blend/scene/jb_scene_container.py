
import bpy

from jiko_bridge_client import AssetModel

from ..jb_types import JbContainer
from .jb_scene_asset import JbSceneAsset


class JbSceneContainer(JbSceneAsset):
    """Container and asset management: collections, metadata."""

    def get_container(self, asset: AssetModel) -> JbContainer | None:
        """The container collection of an asset, once it already holds its model."""
        collection = bpy.data.collections.get(self.container_name(asset))
        if collection is None or not collection.objects:
            return None
        return collection

    def create_container(self, asset: AssetModel, file=None) -> JbContainer:
        """The container collection of an asset, linked under the Assets root."""
        root = self._ensure_null("Assets")

        container = self._ensure_null(self.container_name(asset), parent=root)
        self.write_asset(container, asset, file)
        return container

    def _ensure_null(self, name: str, parent=None) -> JbContainer:
        """The collection of the given name, created and linked under the parent when absent."""
        scene = self.source.scene
        collection = bpy.data.collections.get(name)
        if collection is None:
            collection = bpy.data.collections.new(name)
            collection.color_tag = "COLOR_04"

        if parent is None:
            parent = scene.collection if scene else None
        if parent is not None and name not in {child.name for child in parent.children}:
            try:
                parent.children.link(collection)
            except RuntimeError:
                pass

        return collection

    def get_container_from_data(self, data) -> JbContainer | None:
        if isinstance(data, bpy.types.Collection):
            return data if self.is_container(data) else None
        if not isinstance(data, bpy.types.Object):
            return None
        if self.is_instance(data) and self.is_container(data.instance_collection):
            return data.instance_collection
        for collection in data.users_collection:
            if self.is_container(collection):
                return collection
        return None

    def clear_container(self, container) -> None:
        for obj in list(container.objects):
            container.objects.unlink(obj)
            bpy.data.objects.remove(obj, do_unlink=True)

    def prepare_material(self, material, asset) -> None:
        if not AssetModel.from_string(material.name):
            self.rename_object(material, asset.scene_key)

    def cleanup_container(self, container) -> None:
        for obj in list(container.objects):
            if (
                obj.type == "EMPTY"
                and obj.instance_type != "COLLECTION"
                and not obj.children
            ):
                bpy.data.objects.remove(obj, do_unlink=True)
        for child in container.children:
            self.cleanup_container(child)
