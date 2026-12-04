import os

import c4d
<<<<<<< Updated upstream
from jiko_bridge_client import AssetModel, JbExportResult
=======
>>>>>>> Stashed changes

from jiko_bridge_c4d.jb_settings import JbSettings
from jiko_bridge_c4d.jb_types import JbSource
from jiko_bridge_c4d.materials.jb_material_importer import JbMaterialImporter
from jiko_bridge_c4d.scene.jb_scene_file import JbSceneFile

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


class JbScene(JbSceneFile):
    """High-level import / export operations for the active C4D scene."""

    up_axis = "Y"

    def __init__(self, source: JbSource):
        super().__init__()
        self._source = source
        self.settings = JbSettings(source)
        self.materials = JbMaterialImporter(source, self)

    @property
    def source(self) -> JbSource:
        if self._source is None:
            self._source = c4d.documents.GetActiveDocument()
        return self._source

    @property
    def meters_per_unit(self) -> float:
        """Metres in one unit of the active Cinema 4D document."""
        scale, unit = self.source[c4d.DOCUMENT_DOCUNIT].GetUnitScale()
        return UNIT_METERS.get(unit, 0.01) * scale

    def configure_new_scene(self, scene: c4d.documents.BaseDocument) -> None:
        """Apply the units of this scene to a new Cinema 4D document."""
        unit = c4d.UnitScaleData()
        unit.SetUnitScale(self.meters_per_unit, c4d.DOCUMENT_UNIT_M)
        scene[c4d.DOCUMENT_DOCUNIT] = unit

    def finish_asset(self, asset: AssetModel) -> None:
        """Merge the duplicates Cinema 4D makes when one material is imported again."""
        if asset.files_of("material"):
            self.merge_duplicates_materials(asset.scene_key)

    def import_with_temp(self, file, target) -> None:
        with self.temp_source(debug=False) as tmp_doc:
            if not self.import_file(file):
                self.logger.warning("No objects imported for file: %s", file.filepath)
                return
            self._copy_source(tmp_doc, self.source, target)

    def export_with_temp(self, src, ext) -> JbExportResult:
        for obj in src:
            if obj.CheckType(c4d.Oinstance):
                linked = obj[c4d.INSTANCEOBJECT_LINK]
                asset = self.asset_of(linked) if linked else None
                if asset is not None:
                    self.write_asset(obj, asset)
                    obj.SetName(self.instance_name(asset))

        with self.temp_source(
            objects=src,
            debug=False,
        ) as tmp_doc:
            objects = sorted(
                self.walk(tmp_doc.GetObjects()), key=self.get_depth, reverse=True
            )
            self.replace_instances_with_placeholders(
                objects,
                tmp_doc,
            )
            tmp_doc.ExecutePasses(None, True, True, True, c4d.BUILDFLAGS_NONE)
            editable_objects = sorted(
                self.walk(tmp_doc.GetObjects()), key=self.get_depth, reverse=True
            )
            self._make_editable(editable_objects)
            return self.export_file(ext)

    def get_project_filepath(self) -> str | None:
        path = self.source.GetDocumentPath()
        name = self.source.GetDocumentName()
        if path and name:
            return os.path.join(path, name)

        self.logger.warning("Please save the project before exporting.")
        return None
