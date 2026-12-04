from typing import TypeGuard

<<<<<<< Updated upstream
from jiko_bridge_usd import JbScene as JbUsdScene
=======
>>>>>>> Stashed changes
from pxr import UsdGeom

from jiko_bridge_houdini.jb_settings import JbSettings
from jiko_bridge_houdini.jb_types import JbContainer, JbMaterial, JbObject
from jiko_bridge_houdini.jb_types import JbSceneBase as JbSceneContract
<<<<<<< Updated upstream
=======
from jiko_bridge_usd import JbScene as JbUsdScene
>>>>>>> Stashed changes


class JbSceneBase(JbSceneContract):
    """Houdini scene that delegates the shared USD work to JbUsdScene."""

    def __init__(self, source):
        self._source = source
        self.settings = JbSettings(source)
        self._containers = {}
        self.usd_scene = JbUsdScene(
            source, self.settings, self.up_axis, self.meters_per_unit
        )

    @property
    def source(self):
        """The sublayer node the plugin works in, its own local scene."""
        return self._source

    @property
    def up_axis(self) -> str:
        """Up axis the Houdini project stage declares."""
        return UsdGeom.GetStageUpAxis(self.source.stage()).upper()

    @property
    def meters_per_unit(self) -> float:
        """Metres in one unit of the Houdini project stage."""
        return UsdGeom.GetStageMetersPerUnit(self.source.stage())

    def configure_new_scene(self, scene) -> None:
        """Apply the units and the up axis of the project to a new layer or stage."""
        self.usd_scene.configure_new_scene(scene)

    def container_key(self, container) -> str:
        """Stable key of one container, unique inside the scene."""
        return self.usd_scene.container_key(container)

    def walk(self, root):
        """Call *fn* for every object in the root hierarchy (pre-order)."""
        return self.usd_scene.walk(root)

    def get_children(self, obj):
        """Return the children of the given object or container."""
        return self.usd_scene.get_children(obj)

    def remove_object(self, obj) -> None:
        """Remove the given object from the scene."""
        self.usd_scene.remove_object(obj)

    def rename_object(self, obj, name: str) -> None:
        """Rename the given object in the scene."""
        self.usd_scene.rename_object(obj, name)

    def is_container(self, obj) -> TypeGuard[JbContainer]:
        """Whether the given data is one of the scene's asset containers."""
        return self.usd_scene.is_container(obj)

    def is_material(self, obj) -> TypeGuard[JbMaterial]:
        """Whether the given data is a material of the scene."""
        return self.usd_scene.is_material(obj)

    def is_object(self, obj) -> TypeGuard[JbObject]:
        """Whether the given data is an object of the scene, not a container or a material."""
        return self.usd_scene.is_object(obj)

    def is_instance(self, obj) -> TypeGuard[JbObject]:
        """Whether the object instances another asset instead of holding its own data."""
        return self.usd_scene.is_instance(obj)

    def get_materials_from_objects(self, objects):
        """Return materials used by the given objects."""
        return self.usd_scene.get_materials_from_objects(objects)

    def get_parent(self, obj):
        """Return the parent of the given object, or None when it is a root."""
        return self.usd_scene.get_parent(obj)

    def asset_of(self, data):
        """Return the asset stored on the given scene data itself, without resolving it."""
        return self.usd_scene.asset_of(data)

    def read_asset(self, data):
        """Return the asset the given scene data stands for, resolved up to its container."""
        return self.usd_scene.read_asset(data)

    def write_asset(self, data, asset, file=None) -> None:
        """Store the asset in the custom properties of the given scene data."""
        self.usd_scene.write_asset(data, asset, file)

    def prepare_material(self, material, asset) -> None:
        """Give a resolved material its asset."""
        self.usd_scene.prepare_material(material, asset)

    def get_container(self, asset):
        """Get the container of the given asset, once it already holds its model."""
        return self.usd_scene.get_container(asset)

    def create_container(self, asset, file=None):
        """Create the container of the given asset and store its asset data."""
        container = self.usd_scene.create_container(asset, file)
        self._containers[asset] = container
        return container

    def get_container_from_data(self, data):
        """Return the container the given scene data stands for, itself when it already is one."""
        return self.usd_scene.get_container_from_data(data)

    def create_instance(self, container, asset, parent=None, source=None):
        """Create an instance of an asset container, placed under the given parent."""
        return self.usd_scene.create_instance(container, asset, parent, source)

    def get_names_from_placeholder(self, obj):
        """Extract placeholder info from objects and remove them."""
        return self.usd_scene.get_names_from_placeholder(obj)

    def replace_instances_with_placeholders(self, objects, source):
        """Replace instances in the list with placeholders."""
        return self.usd_scene.replace_instances_with_placeholders(objects, source)

    def create_placeholder(self, asset_model, transform, source):
        """Create a placeholder object in the scene based on the info."""
        return self.usd_scene.create_placeholder(asset_model, transform, source)
