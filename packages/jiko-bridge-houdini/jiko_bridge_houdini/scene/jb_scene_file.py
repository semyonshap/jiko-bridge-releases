"""Houdini file operations: model import and the assembled stage."""

import math
import os
from pathlib import Path
from typing import cast

import hou
from pxr import Tf

from jiko_bridge_client import AssetModel
from pxr import Tf

from jiko_bridge_houdini.jb_utils import source_path
from jiko_bridge_houdini.scene.jb_scene_camera import JbSceneCamera


class JbSceneFile(JbSceneCamera):
    """Houdini implementation of file operations."""

    def import_file(self, file) -> bool:
        """Convert one model file into the temporary scene of the running import."""
        source = source_path(file.filepath)
        suffix = Path(source).suffix.lower()
        if suffix in (".abc",):
            return self._import_alembic(file)
        if suffix == ".fbx":
            return self._import_fbx(file)
        self.message(
            f"Cannot import {source}: {suffix or 'no extension'} is not a convertible format"
        )
        return False

    def _import_fbx(self, file) -> bool:
        """Bake one FBX source into the temp scene: its cameras and its geometry."""
        source = source_path(file.filepath)
        cameras = self._fbx_cameras(source)
        meters = self._import_meters_per_unit(file)
        geometry = self._load_geometry(source, report=not cameras)
        if geometry is None:
            return cameras
        self._fbx_placeholders(geometry)
        self._convert_units(geometry, meters)
        self._convert_geometry(source, geometry)
        return True

    def _import_meters_per_unit(self, file) -> float:
        """Metres in one unit of a file, or one when the import keeps the file units."""
        if not self.settings.get_convert_space():
            return 1.0
        return AssetModel.file_meters_per_unit(file)

    def _fbx_placeholders(self, geometry: hou.Geometry) -> None:
        """Bake the placement attributes of every FBX placeholder into one transform matrix."""
        translations = geometry.findPointAttrib("fbx_translation")
        if translations is None:
            return
        rotations = geometry.findPointAttrib("fbx_rotation")
        scales = geometry.findPointAttrib("fbx_scale")
        materials = geometry.findPrimAttrib("shop_materialpath")
        placeholder, transform = self._placeholder_attribs(geometry)
        for prim in geometry.prims():
            if prim.numVertices() != 4:
                continue
            matrix = self._fbx_matrix(prim, translations, rotations, scales)
            prim.setAttribValue(transform, matrix.asTuple())
            material = prim.attribValue(materials) if materials else ""
            prim.setAttribValue(placeholder, str(material or ""))

    @staticmethod
    def _fbx_matrix(
        prim: hou.Prim,
        translations: hou.Attrib,
        rotations: hou.Attrib | None,
        scales: hou.Attrib | None,
    ) -> hou.Matrix4:
        """The object transform one FBX polygon carries on its first point."""
        point = prim.points()[0]  # type: ignore[attr-defined]
        rotation = point.attribValue(rotations) if rotations else (0.0, 0.0, 0.0)
        scale = point.attribValue(scales) if scales else (1.0, 1.0, 1.0)
        return hou.hmath.buildTransform(
            {
                "translate": tuple(
                    float(value) for value in point.attribValue(translations)
                ),
                "rotate": tuple(math.degrees(float(value)) for value in rotation),
                "scale": tuple(float(value) for value in scale),
            }
        )

    def _placeholder_attribs(
        self, geometry: hou.Geometry
    ) -> tuple[hou.Attrib, hou.Attrib]:
        """Asset name and transform attributes of placeholders, created when missing."""
        placeholder = geometry.findPrimAttrib("jiko_placeholder") or geometry.addAttrib(
            hou.attribType.Prim, "jiko_placeholder", ""
        )
        transform = geometry.findPrimAttrib("jiko_transform") or geometry.addAttrib(
            hou.attribType.Prim, "jiko_transform", [0.0] * 16
        )
        return placeholder, transform

    def _scale_placements(self, geometry: hou.Geometry, meters_per_unit: float) -> None:
        """Convert the translation of every placeholder matrix from file units into metres."""
        transform = geometry.findPrimAttrib("jiko_transform")
        if transform is None:
            return
        for prim in geometry.prims():
            values = cast(tuple[float, ...], prim.attribValue(transform))
            if not any(values):
                continue
            matrix = hou.Matrix4(values)
            for column in range(3):
                matrix.setAt(3, column, values[12 + column] * meters_per_unit)
            prim.setAttribValue(transform, matrix.asTuple())

    def _convert_units(self, geometry: hou.Geometry, meters_per_unit: float) -> None:
        """Bring the points and the placement matrices of a file from its units into metres."""
        if abs(meters_per_unit - 1.0) < 1e-9:
            return
        self._scale_placements(geometry, meters_per_unit)
        scale = hou.Vector3(meters_per_unit, meters_per_unit, meters_per_unit)
        geometry.transform(hou.hmath.buildScale(scale))

    def _import_alembic(self, file) -> bool:
        """Convert an Alembic file, marking the quads its placeholders ask for."""
        source = source_path(file.filepath)
        meters = self._import_meters_per_unit(file)
        geometry = self._load_geometry(source)
        if geometry is None:
            return False
        self._alembic_names(geometry)
        self._alembic_placeholders(geometry)
        self._convert_units(geometry, meters)
        self._convert_geometry(source, geometry)
        return True

    def _alembic_names(self, geometry: hou.Geometry) -> None:
        """Name every Alembic primitive after the owner of its object path."""
        attribute = geometry.findPrimAttrib("path") or geometry.addAttrib(
            hou.attribType.Prim, "path", ""
        )
        for prim in geometry.prims():
            if prim.type().name() != "AlembicRef":
                continue
            parts = str(prim.intrinsicValue("abcobjectpath")).split("/")
            if len(parts) > 1:
                prim.setAttribValue(attribute, parts[-2])

    def _alembic_placeholders(self, geometry: hou.Geometry) -> None:
        """Mark the quad of every Alembic placeholder with its asset name and matrix."""
        placeholder, transform = self._placeholder_attribs(geometry)
        for prim in geometry.prims():
            if (
                prim.type().name() != "AlembicRef"
                or prim.intrinsicValue("abcpointcount") != 4
            ):
                continue
            name = str(prim.intrinsicValue("abcfaceset"))
            if not name:
                continue
            prim.setAttribValue(placeholder, name)
            packed = cast(tuple[float, ...], prim.intrinsicValue("packedfulltransform"))
            matrix = hou.Matrix4(packed)
            prim.setAttribValue(transform, matrix.asTuple())

    def _load_geometry(self, source: str, report: bool = True) -> hou.Geometry | None:
        """Geometry of one convertible file in its own units, or None when it cannot be read."""
        geometry = hou.Geometry()
        try:
            geometry.loadFromFile(source)
        except hou.OperationFailed as error:
            if report:
                self.message(f"Cannot read model file: {source} ({error})")
            return None

        return geometry

    def _convert_geometry(self, source: str, geometry: hou.Geometry) -> None:
        """Convert one geometry into the temporary scene, in front of its cameras."""
        layer = hou.lop.addLockedGeometry(
            Tf.MakeValidIdentifier(os.path.splitext(os.path.basename(source))[0]),
            geometry,
            {"partitionattribs": "shop_materialpath", "prefixpartitionsubsets": "0"},
        )
        self._temp_layer = layer
        self._temp_stage.GetRootLayer().subLayerPaths.append(layer)

    def export_file(self, _ext):
        """Houdini has no asset export yet."""
        self.logger.warning("Houdini file export is not implemented.")

    def _export_fbx(self, _file_path):
        """Houdini has no FBX export yet."""
        self.logger.warning("Houdini FBX export is not implemented.")
