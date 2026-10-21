import os
from typing import Optional

import c4d
from jiko_bridge_c4d.jb_settings import JbSettings
from jiko_bridge_c4d.jb_types import JbSource
from jiko_bridge_c4d.materials.jb_material_importer import JbMaterialImporter
from jiko_bridge_c4d.scene.jb_scene_file import JbSceneFile
from jiko_bridge_client import AssetModel, JbExportResult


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

    def configure_scene(
        self, scene: c4d.documents.BaseDocument, source: c4d.documents.BaseDocument
    ) -> None:
        """Copy the units of a source Cinema 4D document onto a new one."""
        scene[c4d.DOCUMENT_DOCUNIT] = source[c4d.DOCUMENT_DOCUNIT]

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
                if linked:
                    self.copy_asset(linked, obj)

        with self.temp_source(
            objects=src,
            debug=False,
        ) as tmp_doc:
            objects = sorted(self.walk(tmp_doc.GetObjects()), key=self.get_depth, reverse=True)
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

    def get_project_filepath(self) -> Optional[str]:
        path = self.source.GetDocumentPath()
        name = self.source.GetDocumentName()
        if path and name:
            return os.path.join(path, name)

        self.logger.warning("Please save the project before exporting.")
        return None
