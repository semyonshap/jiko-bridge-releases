"""USD asset containers: cache layers, metadata and material bindings."""

import os
from contextlib import contextmanager
from typing import Generator, cast

from jiko_bridge_client import AssetModel
from jiko_bridge_usd.jb_types import JbContainer, JbObject
from jiko_bridge_usd.scene.jb_scene_asset import JbSceneAsset
from pxr import Sdf, Tf, Usd, UsdGeom


class JbSceneContainer(JbSceneAsset):
    """USD implementation of container operations."""

    def get_container(self, asset) -> JbContainer | None:
        path = self.asset_cache_file(asset)
        if not path or not os.path.isfile(path):
            return None
        container = self._containers.get(asset)
        if container is None:
            layer = Sdf.Layer.FindOrOpen(path)
            if layer is None:
                return None
            container = Usd.Stage.Open(layer)
            self._containers[asset] = container
        return container if self.get_children(container) else None

    def create_container(self, asset, file=None) -> JbContainer:
        path = self.asset_cache_file(asset)
        if not path:
            raise RuntimeError(f"The asset has no cache file: {asset.asset_name!r}")
        container = self._containers.get(asset)
        if container is None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            layer = Sdf.Layer.Find(path)
            if layer is None:
                layer = (
                    Sdf.Layer.FindOrOpen(path)
                    if os.path.isfile(path)
                    else Sdf.Layer.CreateNew(path)
                )
            if layer is None:
                raise RuntimeError(f"Cannot open asset layer: {path}")
            if not layer.rootPrims:
                layer.Clear()
                self.set_layer_metrics(layer)
            container = Usd.Stage.Open(layer)
            self._containers[asset] = container
        root = f"/{Tf.MakeValidIdentifier(self.container_name(asset))}"
        prim = container.GetPrimAtPath(root)
        if not prim or not prim.IsValid():
            prim = UsdGeom.Xform.Define(container, root).GetPrim()
        Usd.ModelAPI(prim).SetKind("component")
        if container.GetDefaultPrim() != prim:
            container.SetDefaultPrim(prim)
        self.write_asset(container, asset, file)
        return container

    def clear_container(self, container: JbContainer) -> None:
        """Empty the root layer of one container and restore the metrics clearing drops."""
        layer = container.GetRootLayer()
        layer.Clear()
        self.set_layer_metrics(layer)

    def get_container_from_data(self, data) -> JbContainer | None:
        if isinstance(data, JbContainer):
            return data
        if not isinstance(data, JbObject) or not data:
            return None
        instance = self.instance_root(data)
        if instance is not None:
            for spec in instance.GetPrimStack():
                info = spec.GetInfo("references")
                applied = list(info.GetAppliedItems()) if info else []
                reference = next((item for item in applied if item.assetPath), None)
                if reference is None:
                    continue
                layer = Sdf.Layer.FindOrOpenRelativeToLayer(spec.layer, reference.assetPath)
                if layer is not None:
                    return Usd.Stage.Open(layer)
                break
        asset = self.read_asset(data)
        if asset is None:
            return None
        path = self.asset_cache_file(asset)
        if not path or not os.path.isfile(path):
            return None
        layer = Sdf.Layer.FindOrOpen(path)
        return Usd.Stage.Open(layer) if layer is not None else None

    @contextmanager
    def temp_source(self, asset: AssetModel, file_name: str) -> Generator[Usd.Stage, None, None]:
        """Author into one named layer of an asset, then return to its root layer."""
        stage = self.create_container(asset)
        root = stage.GetRootLayer()
        path = os.path.join(os.path.dirname(root.identifier), file_name).replace("\\", "/")
        layer = Sdf.Layer.Find(path)
        if layer is None:
            layer = (
                Sdf.Layer.FindOrOpen(path) if os.path.isfile(path) else Sdf.Layer.CreateNew(path)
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

    def prepare_material(self, material: JbObject, asset: AssetModel) -> None:
        """Name the material after its asset and store the asset on the socket."""
        if not AssetModel.from_string(material.GetName()):
            self.rename_object(material, asset.scene_key)
        self.write_asset(material, asset)

    def bind_materials(self, container: JbContainer) -> None:
        """Point every placeholder material of one container at the material it names."""
        root = self.container_root(container)
        identity = os.path.normcase(os.path.abspath(container.GetRootLayer().identifier))
        scope = container.GetPrimAtPath(f"{root}/materials")
        if not scope:
            return
        for socket in scope.GetChildren():
            if not socket.IsA("Material"):
                continue
            material = self.asset_of(socket)
            if material is None:
                continue
            path = self.asset_cache_file(material)
            if not path or os.path.normcase(os.path.abspath(path)) == identity:
                continue
            source_file = os.path.join(os.path.dirname(path), "mtl.usd").replace("\\", "/")
            if not os.path.isfile(source_file):
                continue

            prim_path = (
                f"/{Tf.MakeValidIdentifier(self.container_name(material))}"
                f"/materials/{socket.GetName()}"
            )
            self.reference(socket, source_file, prim_path)
