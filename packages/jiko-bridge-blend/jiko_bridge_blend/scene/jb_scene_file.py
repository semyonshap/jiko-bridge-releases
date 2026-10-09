import os
import tempfile
import uuid
from pathlib import Path

import bpy
from jiko_bridge_client import AssetModel, JbExportResult

from .jb_scene_instance import JbSceneInstance


class JbSceneFile(JbSceneInstance):
    """File import/export layer in the scene hierarchy."""

    def __init__(self):
        self.cache_path = os.path.join(tempfile.gettempdir(), "jiko-bridge")
        os.makedirs(self.cache_path, exist_ok=True)

    def get_temp_path(self, ext: str) -> str:
        """Generate a unique temporary file path with the given extension."""
        filename = f"tmp_{uuid.uuid4().hex}.{ext}"
        return os.path.join(self.cache_path, filename)

    def import_file(self, file) -> bool:
        file_path = file.filepath
        if not os.path.exists(file_path):
            self.logger.error("Import file not found: %s", file_path)
            return False

        ext = Path(file_path).suffix.lower().lstrip(".")
        handler = {
            "fbx": self._import_fbx,
            "abc": self._import_alembic,
            "obj": self._import_obj,
            "usd": self._import_usd,
            "usda": self._import_usd,
            "usdc": self._import_usd,
            "glb": self._import_gltf,
            "gltf": self._import_gltf,
        }.get(ext)

        if not handler:
            self.logger.error("Unsupported file extension: %s", ext)
            return False

        return handler(file)

    def _import_fbx(self, file) -> bool:
        file_path = file.filepath
        self.logger.debug("Importing FBX asset: %s", file_path)
        try:
            bpy.ops.import_scene.fbx(
                filepath=file_path,
                use_image_search=False,
                automatic_bone_orientation=True,
            )
        except Exception as e:
            self.logger.error("FBX import failed: %s", e)
            return False
        return True

    def _import_alembic(self, file) -> bool:
        try:
            bpy.ops.wm.alembic_import(
                filepath=file.filepath,
                as_background_job=False,
                scale=AssetModel.file_meters_per_unit(file),
            )
        except Exception as e:
            self.logger.error("Alembic import failed: %s", e)
            return False
        return True

    def _import_obj(self, file) -> bool:
        try:
            bpy.ops.wm.obj_import(filepath=file.filepath)
        except Exception as e:
            self.logger.error("OBJ import failed: %s", e)
            return False
        return True

    def _import_usd(self, file) -> bool:
        try:
            bpy.ops.wm.usd_import(filepath=file.filepath)
        except Exception as e:
            self.logger.error("USD import failed: %s", e)
            return False
        return True

    def _import_gltf(self, file) -> bool:
        try:
            bpy.ops.import_scene.gltf(filepath=file.filepath)
        except Exception as e:
            self.logger.error("GLTF import failed: %s", e)
            return False
        return True

    def _meters_per_unit(self) -> float:
        """Metres in one Blender unit of the scene being exported."""
        scene = self.source.scene
        return scene.unit_settings.scale_length if scene else 1.0

    def export_file(self, ext) -> JbExportResult:
        """Exports the current Blender scene to a file."""
        file_path = self.get_temp_path(ext)
        handler = {
            "fbx": self._export_fbx,
            "abc": self._export_alembic,
        }.get(ext)

        if not handler:
            self.logger.error("Unsupported export extension: %s", ext)
            return None

        return handler(file_path)

    def _export_fbx(self, file_path) -> JbExportResult:
        try:
            bpy.ops.export_scene.fbx(
                filepath=file_path,
                use_selection=False,
                apply_scale_options="FBX_SCALE_UNITS",
                global_scale=1,
                path_mode="COPY",
                embed_textures=False,
                bake_space_transform=False,
                axis_up="Y",
                axis_forward="-Z",
            )
            self.logger.info("FBX exported: %s", file_path)
            return file_path, self._meters_per_unit()
        except Exception as e:
            self.logger.error("FBX export failed: %s", e)
            return None

    def _export_alembic(self, file_path: str) -> JbExportResult:
        try:
            bpy.ops.wm.alembic_export(
                filepath=file_path,
                selected=False,
                face_sets=True,
            )
            self.logger.info("Alembic exported: %s", file_path)
            return file_path, self._meters_per_unit()
        except Exception as e:
            self.logger.error("Alembic export failed: %s", e)
            return None
