"""Cameras of an imported model file, authored into the temporary scene."""

import hou
from pxr import Gf, Tf, Usd, UsdGeom

from jiko_bridge_houdini.scene.jb_scene_temp import JbSceneTemp


class JbSceneCamera(JbSceneTemp):
    """Houdini implementation of camera operations."""

    def _fbx_cameras(self, source: str) -> bool:
        """Convert the cameras of an FBX file into the temporary scene, without keeping nodes."""
        try:
            parent, _ = hou.hipFile.importFBX(
                source,
                import_geometry=False,
                import_joints_and_skin=False,
                import_lights=False,
                import_animation=True,
                import_materials=False,
            )
        except hou.OperationFailed as error:
            self.message(f"Cannot read FBX cameras: {source} ({error})")
            return False
        try:
            cameras = [
                node
                for node in parent.allSubChildren()
                if isinstance(node, hou.ObjNode) and node.type().name() == "cam"
            ]
            for node in cameras:
                self._author_camera(node, parent)
            return bool(cameras)
        finally:
            parent.destroy()

    def _author_camera(self, node: hou.ObjNode, root: hou.ObjNode) -> None:
        """Author one Houdini camera once, or once per animated frame of the import."""
        stage = self._cameras_stage
        camera = UsdGeom.Camera.Define(stage, f"/{Tf.MakeValidIdentifier(node.name())}")
        self._camera_lens(node, camera)
        transform = UsdGeom.Xformable(camera).MakeMatrixXform()
        frames = self._animation_frames(node, root)
        if not frames:
            transform.Set(self._camera_pose(node))
            return
        for frame in frames:
            transform.Set(self._camera_pose(node, frame), Usd.TimeCode(frame))
        stage.GetRootLayer().startTimeCode = min(frames)
        stage.GetRootLayer().endTimeCode = max(frames)

    @staticmethod
    def _animation_frames(node: hou.ObjNode, root: hou.ObjNode) -> list[float]:
        """Every frame one camera node is animated on, sampled off a CHOP when it has none."""
        frames: set[float] = set()
        ancestor: hou.Node | None = node
        while isinstance(ancestor, hou.OpNode):
            for parm in ancestor.parms():
                frames.update(keyframe.frame() for keyframe in parm.keyframes())
            ancestor = ancestor.parent()
        if frames:
            return sorted(frames)
        chop = next(
            (n for n in root.allSubChildren() if isinstance(n, hou.ChopNode)), None
        )
        if chop is None:
            return []
        start, end = chop.sampleRange()
        return [
            float(frame)
            for frame in range(
                int(chop.samplesToFrame(start)), int(chop.samplesToFrame(end)) + 1
            )
        ]

    @staticmethod
    def _camera_pose(node: hou.ObjNode, frame: float | None = None) -> Gf.Matrix4d:
        """World transform of one camera node on one frame, on the current one by default."""
        if frame is None:
            return Gf.Matrix4d(*node.worldTransform().asTuple())
        current = hou.frame()
        hou.setFrame(frame)
        try:
            return Gf.Matrix4d(*node.worldTransform().asTuple())
        finally:
            hou.setFrame(current)

    @staticmethod
    def _camera_lens(node: hou.ObjNode, camera: UsdGeom.Camera) -> None:
        """Copy the lens of one Houdini camera, in the tenths of a world unit USD asks for."""

        def value(name: str, fallback: float) -> float:
            """One camera parameter, or the fallback of a camera that lacks it."""
            parm = node.parm(name)
            return float(parm.eval()) if parm else fallback

        unit = 1.0 / (
            100.0 * UsdGeom.GetStageMetersPerUnit(camera.GetPrim().GetStage())
        )
        width = 25.4 * unit * value("aperture", 1.41732)
        camera.CreateHorizontalApertureAttr().Set(width)
        camera.CreateVerticalApertureAttr().Set(
            width * value("resy", 1080.0) / value("resx", 1920.0)
        )
        camera.CreateFocalLengthAttr().Set(unit * value("focal", 50.0))
        near, far = node.parm("near"), node.parm("far")
        camera.CreateClippingRangeAttr().Set(
            Gf.Vec2f(
                float(near.eval()) if near else 0.1,
                float(far.eval()) if far else 10000.0,
            )
        )
        projection = node.parm("projection")
        chosen = projection.eval() if projection else 0
        camera.CreateProjectionAttr().Set(
            "orthographic"
            if str(chosen).lower() in ("1", "orthographic")
            else "perspective"
        )
