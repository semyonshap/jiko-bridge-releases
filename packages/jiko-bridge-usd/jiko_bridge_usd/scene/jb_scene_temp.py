"""USD temporary layers the import authors into."""

import os
from collections.abc import Generator
from contextlib import contextmanager
from typing import cast

from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade

from jiko_bridge_client import AssetModel
<<<<<<< Updated upstream
from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade
=======
from jiko_bridge_usd.scene.jb_scene_container import JbSceneContainer
>>>>>>> Stashed changes

from jiko_bridge_usd.scene.jb_scene_container import JbSceneContainer


class JbSceneTemp(JbSceneContainer):
    """USD implementation of temp operations: named layers and material placeholders."""

    @contextmanager
    def temp_source(
        self, asset: AssetModel, file_name: str
    ) -> Generator[Usd.Stage, None, None]:
        """Author into one named layer of an asset, then return to its root layer."""
        stage = self.create_container(asset)
        root = stage.GetRootLayer()
        path = os.path.join(os.path.dirname(root.identifier), file_name).replace(
            "\\", "/"
        )
        layer = Sdf.Layer.Find(path)
        if layer is None:
            layer = (
                Sdf.Layer.FindOrOpen(path)
                if os.path.isfile(path)
                else Sdf.Layer.CreateNew(path)
            )
        if layer is None:
            raise RuntimeError(f"Cannot open asset layer: {path}")
        sub_layers = cast(list[str], root.subLayerPaths)
        if file_name not in sub_layers:
            sub_layers.append(file_name)
        target = stage.GetEditTarget()
        stage.SetEditTarget(Usd.EditTarget(layer))
        try:
            yield stage
        finally:
            stage.SetEditTarget(target)

    def create_material_placeholder(self, root: Usd.Prim) -> None:
        """Bind the geometry of a container to one placeholder material per name it asks for."""
        stage = root.GetStage()
        scope = f"{self.container_root(stage)}/materials"
        for mesh in Usd.PrimRange(root):
            if not mesh.IsA("Mesh") or mesh.IsInstanceProxy():
                continue
            subsets = self.subsets(mesh)
            for subset in subsets:
                family = subset.GetAttribute("familyName")
                if family and family.Get() != UsdShade.Tokens.materialBind:
                    family.Set(UsdShade.Tokens.materialBind)
            targets: dict[str, list[Usd.Prim]] = {}
            if subsets:
                targets = {subset.GetName(): [subset] for subset in subsets}
            else:
                bound, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial()
                if bound:
                    targets = {bound.GetPrim().GetName(): [mesh]}
            if not targets:
                continue
            UsdGeom.Scope.Define(stage, scope)
            for name, bound_prims in targets.items():
                path = f"{scope}/{Tf.MakeValidIdentifier(name)}"
                material = UsdShade.Material.Define(stage, path)
                for target in bound_prims:
                    UsdShade.MaterialBindingAPI.Apply(target).Bind(material)
