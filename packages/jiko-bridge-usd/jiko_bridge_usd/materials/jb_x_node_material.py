"""MaterialX Standard Surface implementation of the shared texture channels."""

from pxr import Gf, Sdf, UsdShade

from .jb_base_node_material import JbBaseNodeMaterial


class JbXNodeMaterial(JbBaseNodeMaterial):
    """Author MaterialX shader prims, inputs and connections directly in USD."""

    @property
    def _bsdf(self) -> UsdShade.Shader:
        bsdf = self._make_shader(
            "standard_surface",
            "ND_standard_surface_surfaceshader",
            Sdf.ValueTypeNames.Token,
        )
        self._mat.CreateSurfaceOutput("mtlx").ConnectToSource(bsdf.GetOutput("out"))
        return bsdf

    def _make_texture_node(
        self, channel: str, path: str, color_space: str = "srgb_texture"
    ) -> UsdShade.Shader:
        if channel == "normal":
            data_type, usd_type = "vector3", Sdf.ValueTypeNames.Vector3f
        elif channel in ("basecolor", "emissive", "opacity"):
            data_type, usd_type = "color3", Sdf.ValueTypeNames.Color3f
        else:
            data_type, usd_type = "float", Sdf.ValueTypeNames.Float
        texture = self._make_shader(channel, f"ND_image_{data_type}", usd_type)
        filename = texture.CreateInput("file", Sdf.ValueTypeNames.Asset)
        filename.Set(Sdf.AssetPath(path))
        filename.GetAttr().SetColorSpace(color_space)
        # Explicit UVs also work in renderers that do not infer defaultgeomprop.
        texcoord = self._make_shader(
            "texcoord", "ND_texcoord_vector2", Sdf.ValueTypeNames.Float2
        )
        texcoord.CreateInput("index", Sdf.ValueTypeNames.Int).Set(0)
        texture.CreateInput("texcoord", Sdf.ValueTypeNames.Float2).ConnectToSource(
            texcoord.GetOutput("out")
        )
        return texture

    def _wire_basecolor(self, path: str) -> None:
        texture = self._make_texture_node("basecolor", path)
        self._bsdf.CreateInput(
            "base_color", Sdf.ValueTypeNames.Color3f
        ).ConnectToSource(texture.GetOutput("out"))
        self._connect_ao()

    def _wire_metallic(self, path: str) -> None:
        texture = self._make_texture_node("metallic", path, "raw")
        self._bsdf.CreateInput("metalness", Sdf.ValueTypeNames.Float).ConnectToSource(
            texture.GetOutput("out")
        )

    def _wire_roughness(self, path: str) -> None:
        texture = self._make_texture_node("roughness", path, "raw")
        self._bsdf.CreateInput(
            "specular_roughness", Sdf.ValueTypeNames.Float
        ).ConnectToSource(texture.GetOutput("out"))

    def _wire_normal(self, path: str) -> None:
        texture = self._make_texture_node("normal", path, "raw")
        normal = self._make_shader(
            "normal_map", "ND_normalmap", Sdf.ValueTypeNames.Vector3f
        )
        normal.CreateInput("in", Sdf.ValueTypeNames.Vector3f).ConnectToSource(
            texture.GetOutput("out")
        )
        self._bsdf.CreateInput("normal", Sdf.ValueTypeNames.Vector3f).ConnectToSource(
            normal.GetOutput("out")
        )

    def _wire_emissive(self, path: str) -> None:
        texture = self._make_texture_node("emissive", path)
        bsdf = self._bsdf
        bsdf.CreateInput("emission", Sdf.ValueTypeNames.Float).Set(1.0)
        bsdf.CreateInput("emission_color", Sdf.ValueTypeNames.Color3f).ConnectToSource(
            texture.GetOutput("out")
        )

    def _wire_opacity(self, path: str) -> None:
        texture = self._make_texture_node("opacity", path, "raw")
        self._bsdf.CreateInput("opacity", Sdf.ValueTypeNames.Color3f).ConnectToSource(
            texture.GetOutput("out")
        )

    def _wire_height(self, path: str) -> None:
        texture = self._make_texture_node("height", path, "raw")
        # Match Blender's displacement midpoint of 0.5.
        offset = self._make_shader(
            "height_offset", "ND_subtract_float", Sdf.ValueTypeNames.Float
        )
        offset.CreateInput("in1", Sdf.ValueTypeNames.Float).ConnectToSource(
            texture.GetOutput("out")
        )
        offset.CreateInput("in2", Sdf.ValueTypeNames.Float).Set(0.5)
        displacement = self._make_shader(
            "displacement", "ND_displacement_float", Sdf.ValueTypeNames.Token
        )
        displacement.CreateInput(
            "displacement", Sdf.ValueTypeNames.Float
        ).ConnectToSource(offset.GetOutput("out"))
        self._mat.CreateDisplacementOutput("mtlx").ConnectToSource(
            displacement.GetOutput("out")
        )
        self._mat.CreateSurfaceOutput("mtlx").ConnectToSource(
            self._bsdf.GetOutput("out")
        )

    def _wire_ao(self, path: str) -> None:
        self._make_texture_node("ao", path, "raw")
        self._connect_ao()

    def _connect_ao(self) -> None:
        """Multiply base color by AO regardless of the order the files arrive in."""
        stage = self._mat.GetPrim().GetStage()
        ao = UsdShade.Shader.Get(stage, self._mat.GetPath().AppendChild("ao"))
        if not ao:
            return
        base = UsdShade.Shader.Get(stage, self._mat.GetPath().AppendChild("basecolor"))
        multiply = self._make_shader(
            "ao_mix", "ND_multiply_color3FA", Sdf.ValueTypeNames.Color3f
        )
        color = multiply.CreateInput("in1", Sdf.ValueTypeNames.Color3f)
        if base:
            color.ConnectToSource(base.GetOutput("out"))
        else:
            color.Set(Gf.Vec3f(0.8))
        multiply.CreateInput("in2", Sdf.ValueTypeNames.Float).ConnectToSource(
            ao.GetOutput("out")
        )
        self._bsdf.CreateInput(
            "base_color", Sdf.ValueTypeNames.Color3f
        ).ConnectToSource(multiply.GetOutput("out"))
