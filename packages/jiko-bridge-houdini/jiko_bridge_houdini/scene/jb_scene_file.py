"""Houdini file operations: model import and the assembled stage."""

import math
from pathlib import Path

import hou
from jiko_bridge_houdini.jb_types import (
    ALEMBIC_EXTENSIONS,
    ALEMBIC_FACESET,
    ALEMBIC_POINTS,
    ALEMBIC_PRIM,
    CONVERTED_EXTENSIONS,
    PACKED_TRANSFORM,
    PLACEHOLDER_MATERIAL,
    PLACEHOLDER_POINTS,
    PLACEHOLDER_TRANSFORM,
)
from jiko_bridge_houdini.jb_utils import source_path
from jiko_bridge_houdini.scene.jb_scene_instance import (
    FBX_ROTATION,
    FBX_SCALE,
    FBX_TRANSLATION,
)
from jiko_bridge_houdini.scene.jb_scene_temp import JbSceneTemp
from jiko_bridge_houdini.utils.jb_utils_fbx import DEFAULT_METERS_PER_UNIT, fbx_meters_per_unit
from pxr import Gf, Sdf, Usd, UsdGeom


class JbSceneFile(JbSceneTemp):
    """Houdini implementation of file operations."""

    def import_file(self, file_path: str) -> bool:
        """Convert one model file into the temporary scene of the running import."""
        source = source_path(file_path)
        suffix = Path(source).suffix.lower()
        if suffix in ALEMBIC_EXTENSIONS:
            return self._import_alembic(source)
        if suffix in CONVERTED_EXTENSIONS:
            return self._import_fbx(file_path)
        self.message(
            f"Cannot import {source}: {suffix or 'no extension'} is not a convertible format"
        )
        return False

    def _import_fbx(self, file_path: str) -> bool:
        """Bake the units of one FBX source into its geometry and its placeholders."""
        source = source_path(file_path)
        geometry = self._load_geometry(source)
        if geometry is None:
            return False
        units = self._file_units(source, Path(source).suffix.lower())
        if units != 1.0:
            geometry.transform(hou.hmath.buildScale(units, units, units))
        self._lock_geometry(source, geometry)
        self._fbx_placeholders(units)
        return True

    def _fbx_placeholders(self, units: float) -> None:
        """Bake the placement attributes of every FBX placeholder into one transform matrix."""
        time = Usd.TimeCode.Default()
        for prim in self._temp_stage.Traverse():
            if not prim.IsA(UsdGeom.Mesh):
                continue
            points = UsdGeom.Mesh(prim).GetPointsAttr().Get(time)
            if points is None or len(points) != PLACEHOLDER_POINTS:
                continue
            translation = self._primvar(prim, FBX_TRANSLATION, time)
            if translation is None:
                continue
            rotation = self._primvar(prim, FBX_ROTATION, time) or (0.0, 0.0, 0.0)
            scale = self._primvar(prim, FBX_SCALE, time) or (1.0, 1.0, 1.0)
            transform = hou.hmath.buildTransform(
                {
                    "translate": tuple(float(value) * units for value in translation),
                    "rotate": tuple(math.degrees(float(value)) for value in rotation),
                    "scale": tuple(float(value) for value in scale),
                }
            )
            prim.CreateAttribute(
                f"primvars:{PLACEHOLDER_TRANSFORM}", Sdf.ValueTypeNames.Matrix4d, custom=True
            ).Set(Gf.Matrix4d(*transform.asTuple()))

    def _import_alembic(self, source: str) -> bool:
        """Convert an Alembic file, marking the quads its placeholders ask for."""
        geometry = self._load_geometry(source)
        if geometry is None:
            return False
        self._alembic_placeholders(source, geometry)
        return True

    def _alembic_placeholders(self, source: str, geometry: hou.Geometry) -> None:
        """Mark the quad of every Alembic placeholder with its asset name and matrix."""
        markers = []
        for prim in geometry.prims():
            if prim.type().name() != ALEMBIC_PRIM:
                continue
            if prim.intrinsicValue(ALEMBIC_POINTS) != PLACEHOLDER_POINTS:
                continue
            prim.geometry()
            name = str(prim.intrinsicValue(ALEMBIC_FACESET))
            if not name:
                continue
            matrix = hou.Matrix4(prim.intrinsicValue(PACKED_TRANSFORM))
            markers.append((matrix.extractTranslates(), name, matrix))
        self._lock_geometry(source, geometry)
        cache = UsdGeom.XformCache(Usd.TimeCode.Default())
        for center, name, matrix in markers:
            quad = None
            for candidate in self._temp_stage.Traverse():
                if not candidate.IsA(UsdGeom.Mesh):
                    continue
                points = UsdGeom.Mesh(candidate).GetPointsAttr().Get()
                if points is None or len(points) != PLACEHOLDER_POINTS:
                    continue
                middle = Gf.Vec3d(
                    *(
                        sum(float(point[axis]) for point in points) / len(points)
                        for axis in range(3)
                    )
                )
                world = cache.GetLocalToWorldTransform(candidate).Transform(middle)
                if all(abs(world[axis] - center[axis]) < 0.01 for axis in range(3)):
                    quad = candidate
                    break
            if quad is None:
                self.message(f"Cannot find the quad of placeholder: {name}")
                continue
            quad.CreateAttribute(
                f"primvars:{PLACEHOLDER_MATERIAL}", Sdf.ValueTypeNames.String, custom=True
            ).Set(name)
            quad.CreateAttribute(
                f"primvars:{PLACEHOLDER_TRANSFORM}", Sdf.ValueTypeNames.Matrix4d, custom=True
            ).Set(Gf.Matrix4d(*matrix.asTuple()))

    def _load_geometry(self, source: str) -> hou.Geometry | None:
        """Geometry of one convertible file, or None when the file cannot be read."""
        geometry = hou.Geometry()
        try:
            geometry.loadFromFile(source)
        except hou.OperationFailed:
            self.message(f"Cannot read model file: {source}")
            return None
        return geometry

    def _lock_geometry(self, source: str, geometry: hou.Geometry) -> None:
        """Lock one geometry into the temporary scene, behind its own sublayer."""
        layer_id = hou.lop.addLockedGeometry(self.prim_name(source), geometry)
        self._temp_layer = layer_id
        self._temp_stage.GetRootLayer().subLayerPaths.append(layer_id)

    def export_file(self, _ext):
        """Houdini has no asset export yet."""
        self.logger.warning("Houdini file export is not implemented.")

    def _export_fbx(self, _file_path):
        """Houdini has no FBX export yet."""
        self.logger.warning("Houdini FBX export is not implemented.")

    def _file_units(self, source: str, suffix: str) -> float:
        """Meters per unit of one model file, read from the FBX header when it has one."""
        if not (self.settings.convert_units and suffix == ".fbx"):
            return 1.0
        try:
            return fbx_meters_per_unit(source)
        except ValueError as error:
            self.message(f"{error}, assuming {DEFAULT_METERS_PER_UNIT} meters per unit")
            return DEFAULT_METERS_PER_UNIT
