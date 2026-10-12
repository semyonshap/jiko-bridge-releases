import os
import tempfile
import time
from pathlib import Path
from typing import Any, MutableMapping, Optional

import c4d
from jiko_bridge_c4d.jb_settings import JbSettings
from jiko_bridge_c4d.scene.jb_scene_temp import JbSceneTemp
from jiko_bridge_client import AssetModel, JbExportResult

# Metres in one unit of each Cinema 4D document unit.
UNIT_METERS = {
    c4d.DOCUMENT_UNIT_KM: 1000.0,
    c4d.DOCUMENT_UNIT_M: 1.0,
    c4d.DOCUMENT_UNIT_CM: 0.01,
    c4d.DOCUMENT_UNIT_MM: 0.001,
    c4d.DOCUMENT_UNIT_MICRO: 0.000001,
    c4d.DOCUMENT_UNIT_NM: 0.000000001,
    c4d.DOCUMENT_UNIT_MILE: 1609.344,
    c4d.DOCUMENT_UNIT_YARD: 0.9144,
    c4d.DOCUMENT_UNIT_FOOT: 0.3048,
    c4d.DOCUMENT_UNIT_INCH: 0.0254,
}


def meters_per_unit(doc: c4d.documents.BaseDocument) -> float:
    """Metres in one unit of the given document."""
    scale, unit = doc[c4d.DOCUMENT_DOCUNIT].GetUnitScale()
    return UNIT_METERS.get(unit, 0.01) * scale


# Rotation bringing a file written up a given axis into the Cinema 4D Y up axis.
UP_AXIS_MATRICES = {
    "Z": c4d.utils.MatrixRotX(c4d.utils.DegToRad(-90.0)),
    "X": c4d.utils.MatrixRotZ(c4d.utils.DegToRad(90.0)),
}

# FBX importer option of the up axis a file declares.
FBX_UP_AXIS = {
    "X": c4d.FBXIMPORT_UP_AXIS_X,
    "Y": c4d.FBXIMPORT_UP_AXIS_Y,
    "Z": c4d.FBXIMPORT_UP_AXIS_Z,
}


class JbSceneFile(JbSceneTemp):
    """File import/export layer in the scene hierarchy."""

    settings: JbSettings

    def __init__(self):
        super().__init__()
        self.cache_path = os.path.join(tempfile.gettempdir(), "jiko-bridge")
        os.makedirs(self.cache_path, exist_ok=True)

    def _find_plugin(self, plugin_id: int, plugin_type: int) -> Optional[c4d.plugins.BasePlugin]:
        plug = c4d.plugins.FindPlugin(plugin_id, plugin_type)
        if not plug:
            self.logger.error("Plugin %d not found", plugin_id)
        return plug

    def _get_imexporter(self, plug: c4d.plugins.BasePlugin) -> Optional[MutableMapping[int, Any]]:
        data: dict[str, Any] = {}
        if not plug.Message(c4d.MSG_RETRIEVEPRIVATEDATA, data):
            self.logger.error("Failed to retrieve private data from plugin")
            return None
        imexporter = data.get("imexporter")
        if not imexporter:
            self.logger.error("imexporter not available in plugin data")
        return imexporter

    def _temp_document(self) -> Optional[c4d.documents.BaseDocument]:
        """The temp document, logging an error when it is missing."""
        if self._temp_source is None:
            self.logger.error("No active temp document")
        return self._temp_source

    def _merge_document(self, file_path: str) -> bool:
        doc = self._temp_source
        t = time.time()
        result = c4d.documents.MergeDocument(
            doc, file_path, c4d.SCENEFILTER_OBJECTS | c4d.SCENEFILTER_MATERIALS
        )
        self.logger.debug("Import took %.3fs: %s", time.time() - t, file_path)
        return result

    def _save_document(self, file_path: str, format_id: int) -> bool:
        doc = self._temp_source
        t = time.time()
        result = c4d.documents.SaveDocument(doc, file_path, c4d.SAVEDOCUMENTFLAGS_NONE, format_id)
        self.logger.debug("Export took %.3fs: %s", time.time() - t, file_path)
        return result

    def import_file(self, file) -> bool:
        """Import one asset file into the temp document, converting space when asked."""
        if self._temp_document() is None:
            return False

        ext = Path(file.filepath or "").suffix.lower().lstrip(".")
        handler = {
            "fbx": self._import_fbx,
            "abc": self._import_alembic,
        }.get(ext)

        if not handler:
            self.logger.error("Unsupported file extension: %s", ext)
            return False

        if not handler(file):
            return False

        return True

    def _import_fbx(self, file) -> bool:
        file_path = file.filepath
        plug = self._find_plugin(c4d.FORMAT_FBX_IMPORT, c4d.PLUGINTYPE_SCENELOADER)
        if not plug:
            return False

        imex = self._get_imexporter(plug)
        if imex:
            imex[c4d.FBXIMPORT_CAMERAS] = True
            imex[c4d.FBXIMPORT_LIGHTS] = True
            imex[c4d.FBXIMPORT_SINGLE_MAT_SELECTIONTAGS] = False
            imex[c4d.FBXIMPORT_UP_AXIS] = FBX_UP_AXIS.get(
                AssetModel.file_up_axis(file) or "", c4d.FBXIMPORT_UP_AXIS_Y
            )

        result = self._merge_document(file_path)
        if not result:
            self.logger.error("FBX import failed: %s", file_path)
            return False

        return result

    def _import_alembic(self, file) -> bool:
        file_path = file.filepath
        plug = self._find_plugin(c4d.FORMAT_ABCIMPORT, c4d.PLUGINTYPE_SCENELOADER)
        if not plug:
            return False

        imex = self._get_imexporter(plug)
        if imex:
            imex[c4d.ABCIMPORT_SCALE] = self._alembic_scale(file)
            imex[c4d.ABCIMPORT_FACESETS] = True

        result = self._merge_document(file_path)
        if not result:
            self.logger.error("Alembic import failed: %s", file_path)
        return result

    def _alembic_scale(self, file) -> c4d.UnitScaleData:
        """Alembic import scale: the file's unit when converting, one metre otherwise."""
        convert = self.settings.get_convert_space()
        meters = AssetModel.file_meters_per_unit(file) if convert else 1.0

        scale_data = c4d.UnitScaleData()
        scale_data.SetUnitScale(meters, c4d.DOCUMENT_UNIT_M)
        return scale_data

    def _convert_up_axis(self, file) -> None:
        """Rotate the imported objects from the file's up axis into Cinema 4D's Y."""
        axis = AssetModel.file_up_axis(file)
        if axis is None or axis == "Y":
            return

        matrix = UP_AXIS_MATRICES.get(axis)
        if matrix is None:
            self.logger.warning("Unsupported file up axis: %s", axis)
            return

        for obj in self._temp_source.GetObjects():
            obj.SetMl(matrix * obj.GetMl())

        self._temp_source.Message(c4d.MSG_UPDATE)
        self.logger.debug("Converted up axis %s to Y", axis)

    def _generate_path(self, ext: str) -> str:
        filename = f"tmp_{int(time.time())}.{ext}"
        return os.path.join(self.cache_path, filename)

    def _select_all(self, doc: c4d.documents.BaseDocument) -> None:
        objects = self.walk(doc.GetObjects())
        for obj in objects:
            obj.SetBit(c4d.BIT_ACTIVE)

    def export_file(self, ext) -> JbExportResult:
        if self._temp_document() is None:
            return None

        file_path = self._generate_path(ext)
        handler = {
            "fbx": self._export_fbx,
            "abc": self._export_alembic,
            "obj": self._export_obj,
            "usd": self._export_usd,
        }.get(ext)

        if not handler:
            self.logger.error("Unsupported export extension: %s", ext)
            return None

        self._select_all(self._temp_source)
        return handler(file_path)

    def _scale_project(self, doc: c4d.documents.BaseDocument, factor: float) -> None:
        """Rescale the document geometry into metres."""
        if abs(factor - 1.0) < 1e-9:
            return

        for obj in self.walk(doc.GetObjects()):
            if obj.IsInstanceOf(c4d.Opolygon):
                points = obj.GetAllPoints()
                if points:
                    obj.SetAllPoints([point * factor for point in points])
                    obj.Message(c4d.MSG_UPDATE)

            obj.SetRelPos(obj.GetRelPos() * factor)

        self.logger.debug("Project scaled by %s", factor)

    def _export_fbx(self, file_path) -> JbExportResult:
        plug = self._find_plugin(c4d.FORMAT_FBX_EXPORT, c4d.PLUGINTYPE_SCENESAVER)
        if not plug:
            return None

        doc = self._temp_source
        if self.settings.get_convert_space():
            self._scale_project(doc, meters_per_unit(self.source))

            unit_scale = c4d.UnitScaleData()
            unit_scale.SetUnitScale(1, c4d.DOCUMENT_UNIT_M)
            doc[c4d.DOCUMENT_DOCUNIT] = unit_scale

        imex = self._get_imexporter(plug)
        if imex:
            imex[c4d.FBXEXPORT_SELECTION_ONLY] = True
            imex[c4d.FBXEXPORT_ASCII] = False
            imex[c4d.FBXEXPORT_EMBED_TEXTURES] = False

        if not self._save_document(file_path, c4d.FORMAT_FBX_EXPORT):
            self.logger.error("FBX export failed")
            return None

        meters = 1.0 if self.settings.get_convert_space() else meters_per_unit(self.source)
        self.logger.debug("FBX exported: %s", file_path)
        return file_path, meters

    def _export_alembic(self, file_path: str) -> JbExportResult:
        plug = self._find_plugin(c4d.FORMAT_ABCEXPORT, c4d.PLUGINTYPE_SCENESAVER)
        if not plug:
            return None

        imex = self._get_imexporter(plug)
        if imex:
            imex[c4d.ABCEXPORT_SELECTION_ONLY] = True

            unit_scale = c4d.UnitScaleData()
            unit_scale.SetUnitScale(*self.source[c4d.DOCUMENT_DOCUNIT].GetUnitScale())
            imex[c4d.ABCEXPORT_SCALE] = unit_scale

        if not self._save_document(file_path, c4d.FORMAT_ABCEXPORT):
            self.logger.error("Alembic export failed")
            return None

        self.logger.debug("Alembic exported: %s", file_path)
        return file_path, meters_per_unit(self.source)

    def _export_obj(self, _file_path: str) -> JbExportResult:
        return None

    def _export_usd(self, _file_path: str) -> JbExportResult:
        return None
