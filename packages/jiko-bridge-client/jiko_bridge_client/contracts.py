from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from contextlib import contextmanager
from logging import Logger
from typing import Any, Generator, Generic, List, Optional, TypeAlias, TypeVar

from .logger import get_logger
from .models import AssetFile, AssetModel

# DCC-supplied types
JbSourceT = TypeVar("JbSourceT")
JbMatrixT = TypeVar("JbMatrixT")
JbContainerT = TypeVar("JbContainerT")
JbObjectT = TypeVar("JbObjectT")
JbMaterialT = TypeVar("JbMaterialT")

# Exported file: its path and the metres in one of its units.
JbExportResult: TypeAlias = Optional[tuple[str, float]]


class JbSettingsABC(ABC, Generic[JbSourceT]):
    """Abstract base class for per-scene settings storage.

    Besides the general plugin settings it stores the solo history as opaque
    key lists: the storage is DCC-specific, the semantics are not.
    """

    @abstractmethod
    def __init__(self, source: JbSourceT) -> None: ...

    @abstractmethod
    def get_export_format(self) -> str:
        """Return the current export format (e.g. 'fbx', 'abc')."""

    @abstractmethod
    def get_import_with_materials(self) -> bool:
        """Whether model import also resolves and imports the objects' materials."""

    @abstractmethod
    def set_import_with_materials(self, enabled: bool) -> None:
        """Store whether model import also imports materials."""

    def get_convert_space(self) -> bool:
        """Whether an imported file is converted to the scene units and up axis."""
        return False

    def set_convert_space(self, enabled: bool) -> None:
        """Store whether an imported file is converted to the scene units and up axis."""

    @abstractmethod
    def get_solo(self) -> list[list[str]]:
        """Return the stored solo selections, newest first."""

    @abstractmethod
    def set_solo(self, entries: list[list[str]]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""

    @staticmethod
    def encode_solo(keys: list[str]) -> str:
        """Encode one solo selection as a single storable string."""
        return json.dumps([str(key) for key in keys])

    @staticmethod
    def decode_solo(state: str) -> list[str]:
        """Decode one stored solo selection, empty when it is missing or malformed."""
        try:
            keys = json.loads(state or "")
        except (TypeError, ValueError):
            return []
        if not isinstance(keys, list):
            return []
        return [str(key) for key in keys if key]


class JbSceneABC(  # pylint: disable=too-many-public-methods
    ABC,
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Abstract base class for all Jiko Bridge scene operations."""

    # ------------------------------------------------------------------
    # Base
    # ------------------------------------------------------------------

    @abstractmethod
    def __init__(self, source: JbSourceT) -> None: ...

    @property
    @abstractmethod
    def source(self) -> JbSourceT:
        """Return the source scene."""

    @property
    def logger(self) -> Logger:
        """Return the logger instance."""
        return get_logger(type(self).__module__)

    # ------------------------------------------------------------------
    # Scene Objects
    # ------------------------------------------------------------------

    @abstractmethod
    def walk(
        self,
        root: list[JbObjectT | JbContainerT | JbMaterialT],
    ) -> list[JbObjectT | JbContainerT | JbMaterialT]:
        """Call *fn* for every object in the root hierarchy (pre-order)."""

    @abstractmethod
    def get_container_roots(self) -> list[JbContainerT]:
        """Return the containers the scene holds at its root, each of them once."""

    @abstractmethod
    def get_materials_from_objects(self, objects: list[JbObjectT]) -> list[JbMaterialT]:
        """Return materials used by the given objects."""

    @abstractmethod
    def get_selection(self) -> list[JbObjectT | JbContainerT | JbMaterialT]:
        """Return the currently selected objects or materials."""

    def clear_selection(self) -> None:
        """Drop the selection of the scene.

        The default leaves the selection as it is.
        """

    @abstractmethod
    def is_container(self, obj: JbContainerT | JbObjectT) -> bool:
        """Whether the given data is one of the scene's asset containers."""

    @abstractmethod
    def is_material(self, obj: JbObjectT | JbMaterialT) -> bool:
        """Whether the given data is a material of the scene."""

    @abstractmethod
    def is_instance(self, obj: JbObjectT) -> bool:
        """Whether the object instances another asset instead of holding its own data."""

    @abstractmethod
    def remove_object(self, obj: JbObjectT) -> None:
        """Remove the given object from the scene."""

    @abstractmethod
    def rename_object(self, obj: JbObjectT | JbMaterialT, name: str) -> None:
        """Rename the given object in the scene."""

    @abstractmethod
    def get_parent(
        self, obj: JbObjectT | JbContainerT | JbMaterialT
    ) -> Optional[JbObjectT | JbContainerT]:
        """Return the parent of the given object, or None when it is a root."""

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

    def set_container_visible(self, container: JbContainerT, visible: bool | None) -> None:
        """Show, hide or release one container; None lets it inherit from its parent.

        The default leaves the scene as it is.
        """

    def frame_geometry(self) -> None:
        """Move the view onto the geometry the scene currently shows.

        The default leaves the view as it is.
        """

    # ------------------------------------------------------------------
    # Container
    # ------------------------------------------------------------------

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
    def get_container(self, asset: AssetModel) -> Optional[JbContainerT]:
        """Get the container of the given asset, once it already holds its model."""

    @abstractmethod
    def create_container(
        self,
        asset: AssetModel,
        file: Optional[AssetFile] = None,
    ) -> JbContainerT:
        """Create the container of the given asset and store its asset data."""

    @abstractmethod
    def asset_of(self, data: JbObjectT | JbContainerT | JbMaterialT) -> Optional[AssetModel]:
        """Return the asset stored on the given scene data itself, without resolving it."""

    @abstractmethod
    def read_asset(self, data: JbObjectT | JbContainerT | JbMaterialT) -> Optional[AssetModel]:
        """Return the asset the given scene data stands for, resolved up to its container."""

    @abstractmethod
    def write_asset(
        self,
        data: JbContainerT | JbObjectT,
        asset: AssetModel,
        file: Optional[AssetFile] = None,
    ) -> None:
        """Store the asset in the custom properties of the given scene data."""

    def copy_asset(self, src: JbContainerT, dst: JbContainerT | JbObjectT) -> None:
        """Copy the asset of one container onto another object."""
        asset = self.read_asset(src)
        if asset is not None:
            self.write_asset(dst, asset)

    @abstractmethod
    def get_container_from_data(self, data: JbContainerT | JbObjectT) -> Optional[JbContainerT]:
        """Return the container the given scene data stands for, itself when it already is one.

        Data that instances another asset stands for the asset it references.
        """

    def get_containers_from_objects(self, objects: list[JbObjectT]) -> list[JbContainerT]:
        """Return the containers the given objects stand for, each of them once."""
        found: dict[str, JbContainerT] = {}
        for obj in objects:
            container = self.get_container_from_data(obj)
            if container is not None:
                found.setdefault(self.container_key(container), container)
        return list(found.values())

    @abstractmethod
    def move_objects_to_container(self, objects: list[JbObjectT], container: JbContainerT) -> None:
        """Move objects into target collection."""

    def cleanup_container(self, container: JbContainerT) -> None:
        """Remove the empty objects a container keeps after resolving its placeholders."""

    @abstractmethod
    def clear_container(self, container: JbContainerT) -> None:
        """Remove all objects from the container."""

    @abstractmethod
    def get_children(self, obj: JbObjectT | JbContainerT) -> list[JbObjectT | JbContainerT]:
        """Return the children of the given object or container."""

    # ------------------------------------------------------------------
    # Instance
    # ------------------------------------------------------------------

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
        parent: Optional[JbContainerT] = None,
        source: Optional[JbObjectT] = None,
    ) -> Optional[JbObjectT]:
        """Create an instance of an asset container, placed under the given parent."""

    @abstractmethod
    def get_names_from_placeholder(self, obj: JbObjectT) -> List[str]:
        """Extract placeholder info from objects and remove them."""

    @abstractmethod
    def replace_instances_with_placeholders(
        self, objects: list[JbObjectT], source: JbSourceT
    ) -> list[JbObjectT]:
        """Replace instances in the list with placeholders."""

    @abstractmethod
    def create_placeholder(
        self,
        asset_model: AssetModel,
        transform: JbMatrixT,
        source: JbSourceT,
    ) -> JbObjectT:
        """Create a placeholder object in the scene based on the info."""

    # ------------------------------------------------------------------
    # File
    # ------------------------------------------------------------------

    @property
    @abstractmethod
    def up_axis(self) -> str:
        """Up axis the scene writes into exported files."""

    @abstractmethod
    def import_file(self, file: AssetFile) -> bool:
        """Import an asset file into the active scene."""

    @abstractmethod
    def _import_fbx(self, file: AssetFile) -> bool:
        """Import an FBX file into the scene the import works in."""

    @abstractmethod
    def _import_alembic(self, file: AssetFile) -> bool:
        """Import an Alembic file into the scene the import works in."""

    @abstractmethod
    def export_file(self, ext: str) -> JbExportResult:
        """Export the active scene and return the file path with its metres per unit."""

    @abstractmethod
    def _export_fbx(self, file_path: str) -> JbExportResult:
        """Write the scene to an FBX file at the given path."""

    # ------------------------------------------------------------------
    # Temp Scene
    # ------------------------------------------------------------------

    @contextmanager
    @abstractmethod
    def temp_source(self) -> Generator[Any, None, None]:
        """Context manager for the isolated scene the import works in."""
        yield

    # ------------------------------------------------------------------
    # Scene (high-level)
    # ------------------------------------------------------------------

    @abstractmethod
    def import_with_temp(self, file: AssetFile, target: JbContainerT) -> None:
        """Import one asset file into an isolated scene, then copy to target collection."""

    materials: JbMaterialImporterABC[JbSourceT, JbMaterialT]

    def finish_asset(self, asset: AssetModel) -> None:
        """Persist the work of one asset once it is fully imported."""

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

    @abstractmethod
    def export_with_temp(
        self,
        src: list[JbObjectT | JbContainerT],
        ext: str,
    ) -> JbExportResult:
        """Copy objects to isolated scene, replace instances, export."""

    @abstractmethod
    def get_project_filepath(self) -> Optional[str]:
        """Return the current project filepath, if it exists."""


class JbMaterialImporterABC(ABC, Generic[JbSourceT, JbMaterialT]):
    """Abstract base class for Material Importers."""

    @abstractmethod
    def __init__(self, source: JbSourceT, scene: JbSceneABC) -> None: ...

    @abstractmethod
    def get_material_name(self, material: JbMaterialT) -> str | None:
        """Get the name of a material."""

    @abstractmethod
    def import_material(self, asset: AssetModel, file: AssetFile) -> Optional[JbMaterialT]:
        """Import a single material file into the scene."""
