"""Asset containers and their metadata in USD and on the HDA."""

import os

import hou
from jiko_bridge_houdini.jb_types import (
    JbContainer,
    JbObject,
)
from jiko_bridge_houdini.scene.jb_scene_asset import JbSceneAsset
from jiko_bridge_houdini.utils.jb_utils_params import asset_cache_file
from pxr import Sdf, Tf, Usd, UsdGeom


class JbSceneContainer(JbSceneAsset):
    @staticmethod
    def prim_name(source: str) -> str:
        """Prim name of one source file inside an asset container."""
        return Tf.MakeValidIdentifier(os.path.splitext(os.path.basename(source))[0])

    def get_container(self, asset) -> JbContainer | None:
        path = asset_cache_file(self.settings.get("cache_path"), asset)
        if self.settings.get_override() or not path or not os.path.isfile(path):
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
        path = asset_cache_file(self.settings.get("cache_path"), asset)
        if not path:
            raise hou.NodeError(f"The asset has no cache file: {asset.asset_name!r}")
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
                raise hou.NodeError(f"Cannot open asset layer: {path}")
            if self.settings.get_override() or not layer.rootPrims:
                layer.Clear()
                self._set_layer_metrics(layer)
            container = Usd.Stage.Open(layer)
            self._containers[asset] = container
        root = f"/{Tf.MakeValidIdentifier(self.container_name(asset))}"
        prim = container.GetPrimAtPath(root)
        if not prim or not prim.IsValid():
            prim = UsdGeom.Xform.Define(container, root).GetPrim()
        if container.GetDefaultPrim() != prim:
            container.SetDefaultPrim(prim)
        self.write_asset(container, asset, file)
        return container

    def get_container_from_data(self, data) -> JbContainer | None:
        if isinstance(data, JbContainer):
            return data
        if not isinstance(data, JbObject) or not data:
            return None
        if self.is_instance(data):
            for spec in data.GetPrimStack():
                info = spec.GetInfo("references")
                applied = list(info.GetAppliedItems()) if info else []
                reference = next((item for item in applied if item.assetPath), None)
                if reference is None:
                    continue
                layer = Sdf.Layer.FindOrOpenRelativeToLayer(spec.layer, reference.assetPath)
                if layer is not None:
                    return Usd.Stage.Open(layer)
                break
        root = str(data.GetPath()).strip("/").split("/", maxsplit=1)[0]
        stage = self.source.stage()
        if stage is None:
            return None
        for layer in stage.GetLayerStack():
            if layer.defaultPrim == root:
                return Usd.Stage.Open(layer)
        return None

    def clear_container(self, container) -> None:
        if not self.settings.get_override():
            return
        layer = container.GetRootLayer()
        layer.Clear()
        self._set_layer_metrics(layer)

    def bind_materials(self, container: JbContainer) -> None:
        """Point every placeholder material of one container at the material it names."""
        root = self.container_root(container)
        scope = container.GetPrimAtPath(f"{root}/materials")
        if not scope:
            return
        for socket in scope.GetChildren():
            if not socket.IsA("Material"):
                continue
            provider = next(
                (
                    stage
                    for key, stage in self._containers.items()
                    if Tf.MakeValidIdentifier(key.scene_key) == socket.GetName()
                ),
                None,
            )
            if provider is None:
                continue
            source_file = os.path.join(
                os.path.dirname(provider.GetRootLayer().identifier), "mtl.usd"
            ).replace("\\", "/")
            if not os.path.isfile(source_file):
                continue

            prim_path = f"{self.container_root(provider)}/materials/{socket.GetName()}"
            self.reference(socket, source_file, prim_path)
