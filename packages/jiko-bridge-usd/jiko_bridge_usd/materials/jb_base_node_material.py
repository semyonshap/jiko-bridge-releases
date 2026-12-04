"""MaterialX graphs authored directly in USD, without DCC operator nodes."""

from pxr import Sdf, UsdShade


class JbBaseNodeMaterial:
    """The shared channel interface of every Jiko Bridge material builder."""

    def __init__(self):
        self._mat = UsdShade.Material()

    def _wire_channel(self, channel: str, path: str) -> None:
        method = getattr(self, f"_wire_{channel}", None)
        if method is not None:
            method(path)

    def apply_channel(
        self, material: UsdShade.Material, channel: str, path: str
    ) -> None:
        """Add or update a texture channel in the material's USD stage."""
        self._mat = material
        self._wire_channel(channel, path)

    def _make_shader(
        self, name: str, identifier: str, output_type: Sdf.ValueTypeName
    ) -> UsdShade.Shader:
        """Define a shader prim at a stable path so reimport updates it in place."""
        shader = UsdShade.Shader.Define(
            self._mat.GetPrim().GetStage(), self._mat.GetPath().AppendChild(name)
        )
        shader.CreateIdAttr(identifier)
        shader.CreateOutput("out", output_type)
        return shader
