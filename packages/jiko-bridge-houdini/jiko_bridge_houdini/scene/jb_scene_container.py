"""Asset containers and their metadata in USD and on the HDA."""

import os

import hou
from jiko_bridge_houdini.jb_types import (
    JbContainer,
    JbObject,
)
from jiko_bridge_houdini.scene.jb_scene_asset import JbSceneAsset
from jiko_bridge_houdini.utils.jb_utils_params import (
    asset_cache_file,
    cache_key,
    cache_root,
    layer_index,
    set_layer_enabled,
)
from pxr import Sdf, Tf, Usd, UsdGeom


class JbSceneContainer(JbSceneAsset):
    @staticmethod
    def prim_name(source: str) -> str:
        """Prim name of one source file inside an asset container."""
        return Tf.MakeValidIdentifier(os.path.splitext(os.path.basename(source))[0])

    def get_container(self, asset) -> JbContainer | None:
        path = asset_cache_file(self.settings.get("cache_path"), asset)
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
            if not layer.rootPrims:
                layer.Clear()
                self._set_layer_metrics(layer)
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
        path = asset_cache_file(self.settings.get("cache_path"), asset)
        if not path or not os.path.isfile(path):
            return None
        layer = Sdf.Layer.FindOrOpen(path)
        return Usd.Stage.Open(layer) if layer is not None else None

    def clear_container(self, container) -> None:
        """Disable the layer of a container on the scene node before the layer is rewritten."""
        target = cache_key(self.container_key(container))
        index = layer_index(self.source, target) if target else None
        if index is not None:
            set_layer_enabled(self.source, index, False)
        layer = container.GetRootLayer()
        layer.Clear()
        self._set_layer_metrics(layer)

    def attach_container(self, container) -> None:
        """Sublayer one container into the scene node, or turn its entry back on."""
        count = self.source.parm("num_files")
        if count is None:
            return
        path = self.container_key(container)
        index = layer_index(self.source, cache_key(path))
        if index is not None:
            set_layer_enabled(self.source, index, True)
            return
        asset = self.asset_of(container)
        cache_path = self.settings.get("cache_path")
        authored = asset_cache_file(cache_root(cache_path), asset, expand=False) if asset else None
        count.insertMultiParmInstance(count.evalAsInt())
        parm = self.source.parm(f"filepath{count.evalAsInt()}")
        if parm is not None:
            parm.set(authored or path)

    def bind_materials(self, container: JbContainer) -> None:
        """Point every placeholder material of one container at the material it names."""
        root = self.container_root(container)
        identity = container.GetRootLayer().identifier
        scope = container.GetPrimAtPath(f"{root}/materials")
        if not scope:
            return
        for socket in scope.GetChildren():
            if not socket.IsA("Material"):
                continue
            material = self.asset_of(socket)
            if material is None:
                continue
            path = asset_cache_file(self.settings.get("cache_path"), material)
            if not path or cache_key(path) == cache_key(identity):
                continue
            source_file = os.path.join(os.path.dirname(path), "mtl.usd").replace("\\", "/")
            if not os.path.isfile(source_file):
                continue

            prim_path = (
                f"/{Tf.MakeValidIdentifier(self.container_name(material))}"
                f"/materials/{socket.GetName()}"
            )
            self.reference(socket, source_file, prim_path)
