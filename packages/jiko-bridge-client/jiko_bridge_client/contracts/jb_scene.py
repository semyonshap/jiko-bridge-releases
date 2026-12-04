from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from logging import Logger
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    TypeAlias,
    TypeGuard,
    TypeVar,
    cast,
)

from ..logger import get_logger, log_not_implemented
from ..models import AssetFile, AssetModel
from ..trace import Traced

if TYPE_CHECKING:
    from .jb_settings import JbSettingsABC

# pylint: disable=unused-argument

contract_logger = get_logger(__name__)

# DCC-supplied types
JbSourceT = TypeVar("JbSourceT")
JbMatrixT = TypeVar("JbMatrixT")
JbContainerT = TypeVar("JbContainerT")
JbObjectT = TypeVar("JbObjectT")
JbMaterialT = TypeVar("JbMaterialT")

# Exported file: its path and the metres in one of its units.
JbExportResult: TypeAlias = tuple[str, float] | None


class JbSceneBaseABC(
    ABC, Traced, Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
):
    """Abstract base class for the source, logging and axes of a scene."""

    @abstractmethod
    def __init__(self, source: JbSourceT) -> None: ...

    @property
    @abstractmethod
    def source(self) -> JbSourceT:
        """Return the source scene."""
        log_not_implemented(self.logger)
        return cast(JbSourceT, None)

    @property
    def logger(self) -> Logger:
        """Return the logger instance."""
        return get_logger(type(self).__module__)

    @property
    @abstractmethod
    def up_axis(self) -> str:
        """Up axis of the scene, which imported and exported files are converted to."""
        log_not_implemented(self.logger)
        return "Y"

    @property
    @abstractmethod
    def meters_per_unit(self) -> float:
        """Metres in one unit of the environment the scene is authored in."""
        log_not_implemented(self.logger)
        return 1.0

    @abstractmethod
    def configure_new_scene(self, scene: Any) -> None:
        """Apply the units and the up axis of this scene to a new scene."""
        log_not_implemented(self.logger)


class JbSceneViewportABC(
    JbSceneBaseABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for the selection and the view of a scene."""

    capture_size = 512
    capture_prefix = "preview_"
    settings: JbSettingsABC[JbSourceT]

    @abstractmethod
    def get_selection(self) -> list[JbObjectT | JbContainerT | JbMaterialT]:
        """Return the currently selected objects or materials."""
        log_not_implemented(self.logger)
        return []

    def clear_selection(self) -> None:
        """Drop the selection of the scene.

        The default leaves the selection as it is.
        """

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows.

        The default leaves the view as it is.
        """

    def capture_viewport(self) -> str | None:
        """Save what the current view of the scene shows to a temporary image file.

        The file lands in the plugin cache under the preview name prefix. The default
        leaves the file alone and returns None.
        """
        log_not_implemented(self.logger)
        return None


class JbSceneObjectsABC(
    JbSceneViewportABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for the objects and selection of a scene."""

    # ------------------------------------------------------------------
    # Scene Objects
    # ------------------------------------------------------------------

    @abstractmethod
    def walk(
        self,
        root: list[JbObjectT | JbContainerT | JbMaterialT],
    ) -> list[JbObjectT | JbContainerT | JbMaterialT]:
        """Call *fn* for every object in the root hierarchy (pre-order)."""
        log_not_implemented(self.logger)
        return []

    @abstractmethod
    def get_materials_from_objects(self, objects: list[JbObjectT]) -> list[JbMaterialT]:
        """Return materials used by the given objects."""
        log_not_implemented(self.logger)
        return []

    @abstractmethod
    def is_container(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> TypeGuard[JbContainerT]:
        """Whether the given data is one of the scene's asset containers."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def is_object(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> TypeGuard[JbObjectT]:
        """Whether the given data is an object of the scene, not a container or a material."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def is_material(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> TypeGuard[JbMaterialT]:
        """Whether the given data is a material of the scene."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def is_instance(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> TypeGuard[JbObjectT]:
        """Whether the object instances another asset instead of holding its own data."""
        log_not_implemented(self.logger)
        return False

    def collect_selection(
        self,
    ) -> tuple[list[JbContainerT], list[JbObjectT], list[JbMaterialT], list[JbObjectT]]:
        """Split the current selection into containers, objects, materials and instances."""
        containers: list[JbContainerT] = []
        objects: list[JbObjectT] = []
        materials: list[JbMaterialT] = []
        instances: list[JbObjectT] = []
        for item in self.get_selection():
            if self.is_container(item):
                containers.append(item)
            elif self.is_material(item):
                materials.append(item)
            elif self.is_object(item):
                objects.append(item)
                if self.is_instance(item):
                    instances.append(item)
        return containers, objects, materials, instances

    @abstractmethod
    def remove_object(self, obj: JbObjectT) -> None:
        """Remove the given object from the scene."""
        log_not_implemented(self.logger)

    @abstractmethod
    def rename_object(self, obj: JbObjectT | JbMaterialT, name: str) -> None:
        """Rename the given object in the scene."""
        log_not_implemented(self.logger)

    @abstractmethod
    def get_parent(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> JbObjectT | JbContainerT | None:
        """Return the parent of the given object, or None when it is a root."""
        log_not_implemented(self.logger)
        return None

    def get_depth(self, obj: JbObjectT | JbContainerT | JbMaterialT) -> int:
        """Return the depth of the given object in the hierarchy."""
        depth = 0
        parent = self.get_parent(obj)
        while parent is not None:
            depth += 1
            parent = self.get_parent(parent)
        return depth

    def set_visible(self, obj: JbObjectT | JbContainerT, visible: bool | None) -> None:
        """Show or hide one object of the scene; None lets it inherit from its parent.

        The default leaves the scene as it is.
        """

    def set_container_visible(
        self, container: JbContainerT, visible: bool | None
    ) -> None:
        """Show, hide or release one container; None lets it inherit from its parent.

        The default leaves the scene as it is.
        """

    # ------------------------------------------------------------------
    # Container
    # ------------------------------------------------------------------


class JbSceneContainersABC(
    JbSceneObjectsABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for the containers of a scene and the assets they stand for."""

    def container_key(self, container: JbContainerT) -> str:
        """Stable key of one container, unique inside the scene."""
        return str(id(container))

    def is_equal_container(self, a: JbContainerT, b: JbContainerT) -> bool:
        """Whether two containers are the same one of the scene."""
        return self.container_key(a) == self.container_key(b)

    @staticmethod
    def container_name(asset: AssetModel) -> str:
        """Name the scene gives to the container that holds the contents of an asset."""
        return f"Asset_{asset.pack_name}_{asset.asset_name}"

    @abstractmethod
    def get_container(self, asset: AssetModel) -> JbContainerT | None:
        """Get the container of the given asset, once it already holds its model."""
        log_not_implemented(self.logger)
        return None

    @abstractmethod
    def create_container(
        self,
        asset: AssetModel,
        file: AssetFile | None = None,
    ) -> JbContainerT:
        """Create the container of the given asset and store its asset data."""
        log_not_implemented(self.logger)
        return cast(JbContainerT, None)

    @abstractmethod
    def asset_of(
        self, data: JbObjectT | JbContainerT | JbMaterialT
    ) -> AssetModel | None:
        """Return the asset stored on the given scene data itself, without resolving it."""
        log_not_implemented(self.logger)
        return None

    @abstractmethod
    def read_asset(
        self, data: JbObjectT | JbContainerT | JbMaterialT
    ) -> AssetModel | None:
        """Return the asset the given scene data stands for, resolved up to its container."""
        log_not_implemented(self.logger)
        return None

    @abstractmethod
    def write_asset(
        self,
        data: JbContainerT | JbObjectT,
        asset: AssetModel,
        file: AssetFile | None = None,
    ) -> None:
        """Store the asset in the custom properties of the given scene data."""
        log_not_implemented(self.logger)

    def copy_asset(self, src: JbContainerT, dst: JbContainerT | JbObjectT) -> None:
        """Copy the asset of one container onto another object."""
        asset = self.read_asset(src)
        if asset is not None:
            self.write_asset(dst, asset)

    @abstractmethod
    def prepare_material(self, material: JbMaterialT, asset: AssetModel) -> None:
        """Give a resolved material its asset."""
        log_not_implemented(self.logger)

    @abstractmethod
    def get_container_from_data(
        self, data: JbContainerT | JbObjectT
    ) -> JbContainerT | None:
        """Return the container the given scene data stands for, itself when it already is one.

        Data that instances another asset stands for the asset it references.
        """
        log_not_implemented(self.logger)
        return None

    def get_containers_from_objects(
        self, objects: list[JbObjectT]
    ) -> list[JbContainerT]:
        """Return the containers the given objects stand for, each of them once."""
        found: dict[str, JbContainerT] = {}
        for obj in objects:
            container = self.get_container_from_data(obj)
            if container is not None:
                found.setdefault(self.container_key(container), container)
        return list(found.values())

    @abstractmethod
    def clear_container(self, container: JbContainerT) -> None:
        """Remove all objects from the container."""
        log_not_implemented(self.logger)

    def cleanup_container(self, container: JbContainerT) -> None:
        """Remove the empty objects a container keeps after resolving its placeholders."""

    @abstractmethod
    def get_children(
        self, obj: JbObjectT | JbContainerT
    ) -> list[JbObjectT | JbContainerT]:
        """Return the children of the given object or container."""
        log_not_implemented(self.logger)
        return []

    # ------------------------------------------------------------------
    # Instance
    # ------------------------------------------------------------------


class JbSceneInstancesABC(
    JbSceneContainersABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for the instances and placeholders of a scene."""

    @staticmethod
    def instance_name(asset: AssetModel, location: str = "") -> str:
        """Name the scene gives to one instance of an asset, unique per location."""
        if not location:
            return f"Instance_{asset.asset_name}"
        digest = hashlib.sha256(location.encode()).hexdigest()[:5]
        return f"Instance_{asset.asset_name}_{digest}"

    @abstractmethod
    def create_instance(
        self,
        container: JbContainerT,
        asset: AssetModel,
        parent: JbContainerT | None = None,
        source: JbObjectT | None = None,
    ) -> JbObjectT | None:
        """Create an instance of an asset container, placed under the given parent."""
        log_not_implemented(self.logger)
        return None

    def replace_instance(
        self,
        instance: JbObjectT,
        container: JbContainerT,
        asset: AssetModel,
    ) -> JbObjectT:
        """Point an existing instance at the container of another asset.

        The default leaves the instance as it is.
        """
        log_not_implemented(self.logger)
        return instance

    @abstractmethod
    def get_names_from_placeholder(self, obj: JbObjectT) -> list[str]:
        """Extract placeholder info from objects and remove them."""
        log_not_implemented(self.logger)
        return []


class JbSceneHostABC(
    JbSceneInstancesABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for the operations only the host DCC can perform."""

    @abstractmethod
    def get_container_roots(self) -> list[JbContainerT]:
        """Return the containers the scene holds at its root, each of them once."""
        log_not_implemented(self.logger)
        return []

    @abstractmethod
    def move_objects_to_container(
        self, objects: list[JbObjectT], container: JbContainerT
    ) -> None:
        """Move objects into target collection."""
        log_not_implemented(self.logger)

    @abstractmethod
    def replace_instances_with_placeholders(
        self, objects: list[JbObjectT], source: JbSourceT
    ) -> list[JbObjectT]:
        """Replace instances in the list with placeholders."""
        return objects

    @abstractmethod
    def create_placeholder(
        self,
        asset_model: AssetModel,
        transform: JbMatrixT,
        source: JbSourceT,
    ) -> JbObjectT:
        """Create a placeholder object in the scene based on the info."""
        log_not_implemented(self.logger)
        return cast(JbObjectT, None)

    # ------------------------------------------------------------------
    # File
    # ------------------------------------------------------------------


class JbSceneFileABC(
    JbSceneHostABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for file import, export and the temp scenes they need."""

    @abstractmethod
    def import_file(self, _file: AssetFile) -> bool:
        """Import an asset file into the active scene."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def _import_fbx(self, _file: AssetFile) -> bool:
        """Import an FBX file into the scene the import works in."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def _import_alembic(self, _file: AssetFile) -> bool:
        """Import an Alembic file into the scene the import works in."""
        log_not_implemented(self.logger)
        return False

    @abstractmethod
    def export_file(self, _ext: str) -> JbExportResult:
        """Export the active scene and return the file path with its metres per unit."""
        log_not_implemented(self.logger)
        return None

    @abstractmethod
    def _export_fbx(self, _file_path: str) -> JbExportResult:
        """Write the scene to an FBX file at the given path."""
        log_not_implemented(self.logger)
        return None

    # ------------------------------------------------------------------
    # Temp Scene
    # ------------------------------------------------------------------

    @contextmanager
    @abstractmethod
    def temp_source(self) -> Generator[Any, None, None]:
        """Context manager for the isolated scene the import works in."""
        log_not_implemented(self.logger)
        yield

    # ------------------------------------------------------------------
    # Scene (high-level)
    # ------------------------------------------------------------------

    @abstractmethod
    def import_with_temp(self, file: AssetFile, target: JbContainerT) -> None:
        """Import one asset file into an isolated scene, then copy to target collection."""
        log_not_implemented(self.logger)

    materials: JbMaterialImporterABC[JbSourceT, JbMaterialT]

    def finish_asset(self, asset: AssetModel) -> None:
        """Persist the work of one asset once it is fully imported."""
        return

    _messages: list[str]

    @property
    def messages(self) -> list[str]:
        """Everything the last import left unresolved, oldest first."""
        if not hasattr(self, "_messages"):
            self._messages = []
        return self._messages

    def message(self, text: str) -> None:
        """Record one thing this session could not resolve."""
        self.messages.append(text)

    def report_messages(self) -> None:
        """Present what the last import left unresolved; the default logs it."""
        if self.messages:
            self.logger.warning("\n".join(self.messages))

<<<<<<< Updated upstream

=======
>>>>>>> Stashed changes
    @abstractmethod
    def export_with_temp(
        self,
        src: Sequence[JbObjectT | JbContainerT],
        ext: str,
    ) -> JbExportResult:
        """Copy objects to isolated scene, replace instances, export."""
        log_not_implemented(self.logger)
        return None

    @abstractmethod
    def get_project_filepath(self) -> str | None:
        """Return the current project filepath, if it exists."""
        log_not_implemented(self.logger)
        return None


class JbSceneABC(
    JbSceneFileABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Full scene contract: every operation a DCC plugin may be asked to perform."""


class JbMaterialImporterABC(ABC, Generic[JbSourceT, JbMaterialT]):
    """Abstract base class for Material Importers."""

    @abstractmethod
    def __init__(self, source: JbSourceT, scene: JbSceneABC) -> None: ...

    @abstractmethod
    def get_material_name(self, material: JbMaterialT) -> str | None:
        """Get the name of a material."""
        log_not_implemented(contract_logger)
        return None

    @abstractmethod
    def import_material(
        self, asset: AssetModel, file: AssetFile
    ) -> JbMaterialT | None:
        """Import a single material file into the scene."""
        log_not_implemented(contract_logger)
        return None
