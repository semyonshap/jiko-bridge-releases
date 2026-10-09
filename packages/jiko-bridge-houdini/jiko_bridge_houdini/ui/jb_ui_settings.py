"""Settings dialog of the plugin, built with the Qt that ships with Houdini."""

import hou
from hutil.Qt import QtWidgets
from jiko_bridge_houdini.jb_settings import JbSettings

EXPORT_FORMATS = ("fbx", "abc")


class JbUiSettings(QtWidgets.QDialog):
    """Edits the settings of Jiko Bridge and stores them in the hip."""

    def __init__(self, settings: JbSettings, parent=None):
        super().__init__(parent if parent is not None else hou.qt.mainWindow())
        self.setWindowTitle("Jiko Bridge")
        self.settings = settings
        self.export_format = QtWidgets.QComboBox()
        self.export_format.addItems(EXPORT_FORMATS)
        self.export_format.setCurrentText(settings.get_export_format())
        self.import_with_materials = QtWidgets.QCheckBox()
        self.import_with_materials.setChecked(settings.get_import_with_materials())
        self.convert_space = QtWidgets.QCheckBox()
        self.convert_space.setChecked(settings.get_convert_space())
        self.override = QtWidgets.QCheckBox()
        self.override.setChecked(settings.get_override())
        self.cache_path = QtWidgets.QLineEdit(str(settings.get("cache_path")))
        browse = QtWidgets.QPushButton("...")
        browse.setFixedWidth(32)
        browse.clicked.connect(self._choose_cache_path)
        cache_row = QtWidgets.QHBoxLayout()
        cache_row.addWidget(self.cache_path)
        cache_row.addWidget(browse)
        layout = QtWidgets.QFormLayout(self)
        layout.addRow("Export format", self.export_format)
        layout.addRow("Import with materials", self.import_with_materials)
        layout.addRow("Convert units", self.convert_space)
        layout.addRow("Override cached assets", self.override)
        layout.addRow("Cache path", cache_row)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _choose_cache_path(self) -> None:
        """Pick the cache directory, keeping the field untouched when cancelled."""
        chosen = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Cache path", self.cache_path.text()
        )
        if chosen:
            self.cache_path.setText(chosen)

    def accept(self) -> None:
        """Store every setting of the dialog in the hip."""
        self.settings.set_export_format(self.export_format.currentText())
        self.settings.set_import_with_materials(self.import_with_materials.isChecked())
        self.settings.set_convert_space(self.convert_space.isChecked())
        self.settings.set_override(self.override.isChecked())
        self.settings.set("cache_path", self.cache_path.text())
        super().accept()


def show_settings() -> None:
    """Show the settings dialog of the plugin."""
    if not hou.isUIAvailable():
        return
    JbUiSettings(JbSettings()).exec_()
