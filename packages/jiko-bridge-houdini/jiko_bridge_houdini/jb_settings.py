"""Deferred Houdini features implementing the shared contract."""

from jiko_bridge_client import get_logger
from jiko_bridge_houdini.jb_types import JbSettingsBase, JbSource
from jiko_bridge_houdini.jb_utils import absolute_path


class JbSettings(JbSettingsBase):
    """Placeholder until this feature is implemented for Houdini."""

    cache_path: str
    override: bool

    def __init__(self, source: JbSource):
        self.source = source
        self.logger = get_logger(__name__)
        self.cache_path = absolute_path(str(source.evalParm("cache_path")))
        self.override = bool(source.evalParm("override"))

    def get_export_format(self):
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbSettings.get_export_format is not implemented.")

    def get_import_with_materials(self) -> bool:
        """Whether geometry import also imports materials, disabled by default."""
        parm = self.source.parm("import_with_materials")
        return bool(parm.eval()) if parm is not None else False

    def set_import_with_materials(self, enabled: bool) -> None:
        """Store the material import toggle on the HDA."""
        parm = self.source.parm("import_with_materials")
        if parm is not None:
            parm.set(enabled)

    def get_convert_space(self) -> bool:
        """Whether imported files are converted to metres, enabled by default."""
        parm = self.source.parm("convert_space")
        return bool(parm.eval()) if parm is not None else True

    def set_convert_space(self, enabled: bool) -> None:
        """Store the conversion toggle on the HDA."""
        parm = self.source.parm("convert_space")
        if parm is not None:
            parm.set(enabled)

    def load_solo(self) -> list[list]:
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbSettings.load_solo is not implemented.")
        return []

    def save_solo(self, _entries) -> None:
        """Reserved by the common DCC interface."""
        self.logger.warning("Houdini JbSettings.save_solo is not implemented.")
