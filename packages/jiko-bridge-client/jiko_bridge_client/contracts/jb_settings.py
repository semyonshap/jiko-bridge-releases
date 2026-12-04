"""Plugin settings contract and the defaults every DCC plugin shares."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from abc import ABC, abstractmethod
from typing import Generic

from ..logger import get_logger, log_not_implemented
from .jb_scene import JbSourceT

settings_logger = get_logger(__name__)


class JbSettingsABC(ABC, Generic[JbSourceT]):
    """Abstract base class for per-scene settings storage.

    Besides the general plugin settings it stores the solo history as opaque
    key lists: the storage is DCC-specific, the semantics are not.
    """

    @abstractmethod
    def __init__(self, source: JbSourceT) -> None: ...

    def _temp_path(self) -> str:
        """Folder for the files the plugin writes while it works, shared by every DCC."""
        return os.getenv("JIKO_BRIDGE_CACHE") or os.path.join(
            tempfile.gettempdir(), "jiko_bridge"
        )

    def get_defaults(self) -> dict:
        """Default plugin settings, the asset cache living in the shared plugin temp folder."""
        return {
            "export_format": "fbx",
            "import_with_materials": False,
            "convert_space": True,
            "override": False,
            "cache_path": self._temp_path(),
        }

    @abstractmethod
    def get_cache_path(self) -> str:
        """Return the root of the asset cache of the scene."""
        log_not_implemented(settings_logger)
        return self.get_defaults()["cache_path"]

    @abstractmethod
    def set_cache_path(self, _path: str) -> None:
        """Store the root of the asset cache."""
        log_not_implemented(settings_logger)

    def ensure_cache_path(self) -> str:
        """Cache root of the scene, created on disk when it is still missing."""
        path = self.get_cache_path()
        if path:
            os.makedirs(path, exist_ok=True)
        return path

    def get_cache_file(self, ext: str, prefix: str = "tmp_") -> str:
        """Unique path of a temporary file with the given extension, inside the cache."""
        return os.path.join(
            self.ensure_cache_path(), f"{prefix}{uuid.uuid4().hex}.{ext}"
        )

    @abstractmethod
    def get_export_format(self) -> str:
        """Return the current export format (e.g. 'fbx', 'abc')."""
        log_not_implemented(settings_logger)
        return ""

    @abstractmethod
    def get_import_with_materials(self) -> bool:
        """Whether model import also resolves and imports the objects' materials."""
        log_not_implemented(settings_logger)
        return False

    @abstractmethod
    def set_import_with_materials(self, enabled: bool) -> None:
        """Store whether model import also imports materials."""
        log_not_implemented(settings_logger)

    def get_convert_space(self) -> bool:
        """Whether an imported file is converted to the scene units and up axis."""
        return False

    def set_convert_space(self, enabled: bool) -> None:
        """Store whether an imported file is converted to the scene units and up axis."""

    def get_override(self) -> bool:
        """Whether an import rebuilds the assets it depends on instead of reusing them."""
        return False

    def set_override(self, enabled: bool) -> None:
        """Store whether an import rebuilds the assets it depends on."""

    @abstractmethod
    def get_solo(self) -> list[list[str]]:
        """Return the stored solo selections, newest first."""
        log_not_implemented(settings_logger)
        return []

    @abstractmethod
    def set_solo(self, entries: list[list[str]]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""
        log_not_implemented(settings_logger)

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


class JbSettingsPlain(JbSettingsABC[JbSourceT]):
    """Settings that hold their values in memory, the plugin defaults unless given.

    Pass it wherever a DCC settings object is expected to force values without a
    scene, which is how a caller overrides a single setting:

        JbSettingsPlain(export_format="abc", override=True)
    """

    def __init__(self, source: JbSourceT | None = None, **values) -> None:
        self._source = source
        self._values = {**self.get_defaults(), **values}

    def _get(self, key: str):
        """Value of one setting held by this object."""
        return self._values[key]

    def _set(self, key: str, value) -> None:
        """Replace the value of one setting held by this object."""
        self._values[key] = value

    def get_cache_path(self) -> str:
        """Return the root of the asset cache."""
        return str(self._get("cache_path"))

    def set_cache_path(self, path: str) -> None:
        """Store the root of the asset cache."""
        self._set("cache_path", path)

    def get_export_format(self) -> str:
        """Return the current export format."""
        return str(self._get("export_format"))

    def set_export_format(self, fmt: str) -> None:
        """Store the current export format."""
        self._set("export_format", fmt)

    def get_import_with_materials(self) -> bool:
        """Whether model import also imports the objects' materials."""
        return bool(self._get("import_with_materials"))

    def set_import_with_materials(self, enabled: bool) -> None:
        """Store whether model import also imports materials."""
        self._set("import_with_materials", enabled)

    def get_convert_space(self) -> bool:
        """Whether an imported file is converted to the scene units and up axis."""
        return bool(self._get("convert_space"))

    def set_convert_space(self, enabled: bool) -> None:
        """Store whether an imported file is converted to the scene units and up axis."""
        self._set("convert_space", enabled)

    def get_override(self) -> bool:
        """Whether an import rebuilds the assets it depends on instead of reusing them."""
        return bool(self._get("override"))

    def set_override(self, enabled: bool) -> None:
        """Store whether an import rebuilds the assets it depends on."""
        self._set("override", enabled)

    def get_solo(self) -> list[list[str]]:
        """Return the stored solo selections, newest first."""
        return [list(keys) for keys in self._get("solo")]

    def set_solo(self, entries: list[list[str]]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""
        self._set("solo", [list(keys) for keys in entries])
