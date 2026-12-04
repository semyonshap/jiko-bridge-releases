import c4d

from jiko_bridge_c4d.jb_types import JbSettingsBase

COMBO_OPTIONS_EXPORT_FORMAT = [
    "fbx",
    "abc",
]


class JbSettings(JbSettingsBase):
    """Manages plugin settings stored inside the C4D document."""

    _SETTINGS_ID = 1096087
    _SOLO_ID = 1057892
    _MAX_SOLO_SLOTS = 10

    _SETTING_EXPORT_FORMAT = 1057234
    _SETTING_IMPORT_WITH_MATERIALS = 1057235
    _SETTING_CONVERT_SPACE = 1057236
    _SETTING_CACHE_PATH = 1057237
    _SETTING_OVERRIDE = 1057238

    def __init__(self, doc: c4d.documents.BaseDocument):
        self._doc = doc
        self._defaults = self.get_defaults()

    def _get_container(self) -> c4d.BaseContainer:
        return self._doc.GetDataInstance().GetContainer(self._SETTINGS_ID)

    def _save_container(self, bc: c4d.BaseContainer) -> None:
        self._doc.GetDataInstance().SetContainer(self._SETTINGS_ID, bc)

    def get_export_format(self) -> str:
        """Return the export format stored in the document."""
        bc = self._get_container()
        default = COMBO_OPTIONS_EXPORT_FORMAT.index(self._defaults["export_format"])
        index = bc.GetInt32(self._SETTING_EXPORT_FORMAT, default)
        return COMBO_OPTIONS_EXPORT_FORMAT[index]

    def get_cache_path(self) -> str:
        """Return the asset cache root of the document, the plugin temp folder by default."""
        return (
            self._get_container().GetString(self._SETTING_CACHE_PATH)
            or self._defaults["cache_path"]
        )

    def set_cache_path(self, path: str) -> None:
        """Store the asset cache root in the document."""
        bc = self._get_container()
        bc.SetString(self._SETTING_CACHE_PATH, path)
        self._save_container(bc)

    def set_export_format(self, index: int) -> None:
        """Set export format for exporting"""
        bc = self._get_container()
        bc.SetInt32(self._SETTING_EXPORT_FORMAT, index)
        self._save_container(bc)

    def get_import_with_materials(self) -> bool:
        """Whether geometry import also imports materials, disabled by default."""
        default = self._defaults["import_with_materials"]
        return self._get_container().GetBool(
            self._SETTING_IMPORT_WITH_MATERIALS, default
        )

    def set_import_with_materials(self, enabled: bool) -> None:
        """Store the material import toggle in the document."""
        bc = self._get_container()
        bc.SetBool(self._SETTING_IMPORT_WITH_MATERIALS, enabled)
        self._save_container(bc)

    def get_convert_space(self) -> bool:
        """Whether imported files are converted to the document units and Y up axis."""
        default = self._defaults["convert_space"]
        return self._get_container().GetBool(self._SETTING_CONVERT_SPACE, default)

    def set_convert_space(self, enabled: bool) -> None:
        """Store the import conversion toggle in the document."""
        bc = self._get_container()
        bc.SetBool(self._SETTING_CONVERT_SPACE, enabled)
        self._save_container(bc)

    def get_override(self) -> bool:
        """Whether an import rebuilds the assets it depends on instead of reusing them."""
        return self._get_container().GetBool(
            self._SETTING_OVERRIDE, self._defaults["override"]
        )

    def set_override(self, enabled: bool) -> None:
        """Store the dependency override toggle in the document."""
        bc = self._get_container()
        bc.SetBool(self._SETTING_OVERRIDE, enabled)
        self._save_container(bc)

    def get_solo(self) -> list[list[str]]:
        """Return the stored solo selections, newest first."""
        root_bc = self._doc.GetDataInstance().GetContainer(self._SOLO_ID)
        entries: list[list[str]] = []
        for i in range(self._MAX_SOLO_SLOTS):
            if root_bc.FindIndex(i) == -1:
                continue
            keys = self.decode_solo(root_bc.GetString(i, ""))
            if keys:
                entries.append(keys)
        return entries

    def set_solo(self, entries: list[list[str]]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""
        root_bc = c4d.BaseContainer()
        for i, entry in enumerate(entries):
            root_bc.SetString(i, self.encode_solo(entry))

        self._doc.GetDataInstance().SetContainer(self._SOLO_ID, root_bc)
