"""Asset containers and their metadata in USD and on the HDA."""

import os

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_types import (
    JbContainer,
    JbObject,
)
from jiko_bridge_houdini.scene.jb_scene_objects import JbSceneObjects
from jiko_bridge_houdini.utils.jb_utils_params import asset_cache_file
from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade


class JbSceneContainer(JbSceneObjects):
    """Houdini implementation of asset container operations."""

    @staticmethod
    def prim_name(source: str) -> str:
        """Prim name of one source file inside an asset container."""
        return Tf.MakeValidIdentifier(os.path.splitext(os.path.basename(source))[0])

    def set_asset_data(self, container, asset, file=None) -> None:
        """Keep the asset identity on the container prim of its own layer."""
        fields = asset.to_dict()
        asset_type = file.asset_type if file is not None else asset.active_type
        if asset_type:
            fields["assetType"] = asset_type
        prim = self._ensure_prim(container, self.container_root(container))
        values = {key: str(fields[key]) for key in AssetModel.asset_fields if fields.get(key)}
        if values:
            Usd.ModelAPI(prim).SetKind("component")
        for key in AssetModel.asset_fields:
            attribute = prim.CreateAttribute(key, Sdf.ValueTypeNames.String, custom=True)
            if key in values:
                attribute.Set(values[key])

    def _ensure_prim(self, stage: Usd.Stage, path: str) -> Usd.Prim:
        """The prim at the given path, defined as an xform when it is missing."""
        prim = stage.GetPrimAtPath(path)
        if prim and prim.IsValid():
            return prim
        return UsdGeom.Xform.Define(stage, path).GetPrim()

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
        return container if self._has_models(container) else None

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
        prim = self._ensure_prim(
            container, f"/{Tf.MakeValidIdentifier(self.container_name(asset))}"
        )
        if container.GetDefaultPrim() != prim:
            container.SetDefaultPrim(prim)
        self.set_asset_data(container, asset, file)
        return container

    def get_asset_data_from_container(self, container) -> AssetModel | None:
        prim = container.GetPrimAtPath(self.container_root(container))
        fields: dict[str, str] = {}
        if prim:
            for key in AssetModel.asset_fields:
                attribute = prim.GetAttribute(key)
                value = attribute.Get() if attribute else None
                if value:
                    fields[key] = str(value)

        return AssetModel.from_container_fields(
            fields.get("packName"),
            fields.get("assetName"),
            fields.get("assetType"),
            fields.get("vaultName"),
        )

    def copy_asset_data(self, src, dst) -> None:
        if not isinstance(dst, JbContainer):
            return
        asset = self.get_asset_data_from_container(src)
        if asset is None:
            return
        self.set_asset_data(dst, asset)

    def get_containers_from_objects(self, objects) -> list[JbContainer]:
        result: dict[str, JbContainer] = {}
        for obj in objects:
            if isinstance(obj, JbContainer):
                result.setdefault(self.container_key(obj), obj)
        return list(result.values())

    def get_containers_from_instances(self, objects) -> list[JbContainer]:
        result: dict[str, JbContainer] = {}
        for obj in objects:
            if not isinstance(obj, JbObject) or not obj:
                continue
            stage = obj.GetStage()
            if stage is None:
                continue
            references = obj.GetMetadata("references")
            if references is None:
                continue
            for reference in references.GetAppliedItems():
                if not reference.assetPath:
                    continue
                layer = Sdf.Layer.FindOrOpenRelativeToLayer(
                    stage.GetRootLayer(), reference.assetPath
                )
                if layer is None:
                    continue
                container = Usd.Stage.Open(layer)
                result.setdefault(self.container_key(container), container)
                break
        return list(result.values())

    def cleanup_container(self, _container) -> None:
        """Report the placeholders that stayed unresolved."""

    def clear_container(self, container) -> None:
        if not self.settings.get_override():
            return
        root = self.container_root(container)
        layer = container.GetRootLayer()
        layer.Clear()
        self._set_layer_metrics(layer)
        container.SetDefaultPrim(self._ensure_prim(container, root))

    def _has_models(self, container: JbContainer) -> bool:
        """Whether this container already holds geometry or cameras of any model."""
        root = self.container_root(container)
        for path in (self.geometry_path(root), f"{root}/cameras"):
            prim = container.GetPrimAtPath(path)
            if prim and prim.GetChildren():
                return True
        return False

    def bind_materials(self, container: JbContainer) -> None:
        """Bind every material placeholder of one container to what it names."""
        root = self.container_root(container)
        scope = container.GetPrimAtPath(f"{root}/materials")
        if not scope:
            return
        for socket in scope.GetChildren():
            if not socket.HasRelationship("jikoBindingTargets"):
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
            material = UsdShade.Material.Define(container, socket.GetPath())
            self.reference(socket, source_file, prim_path)
            for target in socket.GetRelationship("jikoBindingTargets").GetTargets():
                prim = container.GetPrimAtPath(target)
                if prim:
                    UsdShade.MaterialBindingAPI.Apply(prim).Bind(material)
