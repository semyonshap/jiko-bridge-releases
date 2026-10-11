"""Plugin settings of the current hip, saved with the scene file."""

from __future__ import annotations

import hou
from jiko_bridge_client import get_logger
from jiko_bridge_houdini.jb_types import JbSettingsBase, JbSource
from jiko_bridge_houdini.jb_utils import absolute_path

SESSION_KEY = "jiko_bridge"
DEFAULT_CACHE_PATH = "$HIP/cache/jiko-bridge"

DEFAULTS = {
    "export_format": "fbx",
    "import_with_materials": False,
    "convert_space": True,
    "override": False,
}


def _session():
    """Session module of the current hip, which the Houdini stubs do not declare."""
    return getattr(hou, "session")


class JbSettings(JbSettingsBase):
    """Jiko Bridge settings of the current hip, edited from the settings dialog."""

    def __init__(self, _source: JbSource | None = None):
        self.logger = get_logger(__name__)

    @property
    def values(self) -> dict:
        """Settings dictionary of the current hip, empty until something is stored."""
        stored = getattr(_session(), SESSION_KEY, None)
        if not isinstance(stored, dict):
            stored = {}
            setattr(_session(), SESSION_KEY, stored)
        return stored

    def get(self, key: str):
        """One setting, its default when the hip does not store it."""
        if key == "cache_path":
            return self.values.get(key) or hou.getenv("JIKO_BRIDGE_CACHE") or DEFAULT_CACHE_PATH
        return self.values.get(key, DEFAULTS[key])

    def set(self, key: str, value) -> None:
        """Store one setting in the hip."""
        self.values[key] = value

    @property
    def cache_path(self) -> str:
        """Root of the asset cache of this hip, with Houdini variables expanded."""
        return absolute_path(str(self.get("cache_path")))

    def get_export_format(self) -> str:
        """Return the configured export format, defaulting to FBX."""
        return str(self.get("export_format"))

    def set_export_format(self, value: str) -> None:
        """Store the export format."""
        self.set("export_format", value)

    def get_import_with_materials(self) -> bool:
        """Whether geometry import also imports materials, disabled by default."""
        return bool(self.get("import_with_materials"))

    def set_import_with_materials(self, enabled: bool) -> None:
        """Store the material import toggle."""
        self.set("import_with_materials", bool(enabled))

    def get_convert_space(self) -> bool:
        """Whether imported files are converted to metres, enabled by default."""
        return bool(self.get("convert_space"))

    def set_convert_space(self, enabled: bool) -> None:
        """Store the conversion toggle."""
        self.set("convert_space", bool(enabled))

    def get_override(self) -> bool:
        """Whether cached assets are rebuilt from the bridge on every import."""
        return bool(self.get("override"))

    def set_override(self, enabled: bool) -> None:
        """Store the override toggle."""
        self.set("override", bool(enabled))

    def load_solo(self) -> list[list[str]]:
        """Return the stored solo selections, newest first."""
        entries: list[list[str]] = []
        for state in self.values.get("solo") or []:
            keys = self.decode_solo(state)
            if keys:
                entries.append(keys)
        return entries

    def save_solo(self, entries: list[list[str]]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""
        self.values["solo"] = [self.encode_solo(entry) for entry in entries]
