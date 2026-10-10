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

    def __init__(self, doc: c4d.documents.BaseDocument):
        self._doc = doc

    def _get_container(self) -> c4d.BaseContainer:
        return self._doc.GetDataInstance().GetContainer(self._SETTINGS_ID)

    def _save_container(self, bc: c4d.BaseContainer) -> None:
        self._doc.GetDataInstance().SetContainer(self._SETTINGS_ID, bc)

    def _entry_to_bc(self, objects: list) -> c4d.BaseContainer:
        bc = c4d.BaseContainer()
        for i, obj in enumerate(objects):
            bc.SetLink(i, obj)
        return bc

    def _bc_to_entry(self, bc: c4d.BaseContainer) -> list:
        return [obj for _, obj in bc if isinstance(obj, c4d.BaseObject) and obj.IsAlive()]

    def get_export_format(self) -> str:
        """Return the export format stored in the document."""
        bc = self._get_container()
        index = bc.GetInt32(self._SETTING_EXPORT_FORMAT, 0)
        return COMBO_OPTIONS_EXPORT_FORMAT[index]

    def set_export_format(self, index: int) -> None:
        """Set export format for exporting"""
        bc = self._get_container()
        bc.SetInt32(self._SETTING_EXPORT_FORMAT, index)
        self._save_container(bc)

    def get_import_with_materials(self) -> bool:
        """Whether geometry import also imports materials, disabled by default."""
        return self._get_container().GetBool(self._SETTING_IMPORT_WITH_MATERIALS, False)

    def set_import_with_materials(self, enabled: bool) -> None:
        """Store the material import toggle in the document."""
        bc = self._get_container()
        bc.SetBool(self._SETTING_IMPORT_WITH_MATERIALS, enabled)
        self._save_container(bc)

    def get_convert_space(self) -> bool:
        """Whether imported files are converted to the document units and Y up axis."""
        return self._get_container().GetBool(self._SETTING_CONVERT_SPACE, True)

    def set_convert_space(self, enabled: bool) -> None:
        """Store the import conversion toggle in the document."""
        bc = self._get_container()
        bc.SetBool(self._SETTING_CONVERT_SPACE, enabled)
        self._save_container(bc)

    def load_solo(self) -> list[list]:
        """Return the stored solo selections, newest first."""
        root_bc = self._doc.GetDataInstance().GetContainer(self._SOLO_ID)
        return [
            self._bc_to_entry(root_bc.GetContainer(i))
            for i in range(self._MAX_SOLO_SLOTS)
            if root_bc.FindIndex(i) != -1
        ]

    def save_solo(self, entries: list[list]) -> None:
        """Replace the stored solo selections with the given entries, newest first."""
        root_bc = c4d.BaseContainer()
        for i, entry in enumerate(entries):
            root_bc.SetContainer(i, self._entry_to_bc(entry))

        self._doc.GetDataInstance().SetContainer(self._SOLO_ID, root_bc)
