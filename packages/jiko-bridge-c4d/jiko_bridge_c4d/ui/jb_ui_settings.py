"""Settings dialog of the Cinema 4D plugin."""

import c4d

from jiko_bridge_c4d.jb_settings import COMBO_OPTIONS_EXPORT_FORMAT, JbSettings

IDC_SETTINGS_COMBO = 3001
IDC_SETTINGS_OK = 3002
IDC_SETTINGS_CANCEL = 3003
IDC_SETTINGS_IMPORT_WITH_MATERIALS = 3004
IDC_SETTINGS_CONVERT_SPACE = 3005
IDC_SETTINGS_OVERRIDE = 3006


# pylint: disable=invalid-name, missing-function-docstring
class JbUiSettings(c4d.gui.GeDialog):
    """Dialog with settings jiko bridge."""

    def __init__(self, doc: c4d.documents.BaseDocument):
        super().__init__()
        self._settings = JbSettings(doc)
        self.selected_option = 0

    def CreateLayout(self):
        """Create layout"""
        self.SetTitle("Settings")

        self.GroupBegin(0, c4d.BFH_SCALEFIT, 1, 0, "", 0)
        self.GroupBorderSpace(10, 10, 10, 10)

        self.AddCheckbox(
            IDC_SETTINGS_IMPORT_WITH_MATERIALS,
            c4d.BFH_LEFT,
            0,
            0,
            name="Import with materials",
        )
        self.AddCheckbox(
            IDC_SETTINGS_CONVERT_SPACE, c4d.BFH_LEFT, 0, 0, name="Convert space"
        )
        self.AddCheckbox(
            IDC_SETTINGS_OVERRIDE, c4d.BFH_LEFT, 0, 0, name="Override dependencies"
        )

        self.AddStaticText(0, c4d.BFH_LEFT, 0, 0, name="Export Format:")
        self.AddComboBox(IDC_SETTINGS_COMBO, c4d.BFH_SCALEFIT, 0, 0)
        for i, label in enumerate(COMBO_OPTIONS_EXPORT_FORMAT):
            self.AddChild(IDC_SETTINGS_COMBO, i, label)

        self.GroupEnd()

        self.GroupBegin(0, c4d.BFH_CENTER, 2, 1, "", 0)
        self.GroupBorderSpace(10, 5, 10, 10)
        self.AddButton(IDC_SETTINGS_OK, c4d.BFH_SCALE, name="OK")
        self.AddButton(IDC_SETTINGS_CANCEL, c4d.BFH_SCALE, name="Cancel")
        self.GroupEnd()

        return True

    def InitValues(self):
        self.SetBool(
            IDC_SETTINGS_IMPORT_WITH_MATERIALS,
            self._settings.get_import_with_materials(),
        )
        self.SetBool(IDC_SETTINGS_CONVERT_SPACE, self._settings.get_convert_space())
        self.SetBool(IDC_SETTINGS_OVERRIDE, self._settings.get_override())
        index = COMBO_OPTIONS_EXPORT_FORMAT.index(self._settings.get_export_format())
        self.SetInt32(IDC_SETTINGS_COMBO, index)
        return True

    def Command(self, cmd_id, _msg):
        if cmd_id == IDC_SETTINGS_OK:
            self._settings.set_import_with_materials(
                self.GetBool(IDC_SETTINGS_IMPORT_WITH_MATERIALS)
            )
            self._settings.set_convert_space(self.GetBool(IDC_SETTINGS_CONVERT_SPACE))
            self._settings.set_override(self.GetBool(IDC_SETTINGS_OVERRIDE))
            self._settings.set_export_format(self.GetInt32(IDC_SETTINGS_COMBO))
            self.Close()
        elif cmd_id == IDC_SETTINGS_CANCEL:
            self.Close()
        return True
