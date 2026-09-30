"""Asset containers and their metadata in USD and on the HDA."""

import os
import re
from typing import Any, Mapping

import hou
from jiko_bridge_client import AssetModel
from jiko_bridge_houdini.jb_types import (
    ASSET_FIELDS,
    ASSET_KIND,
    MATERIALS_PRIM,
    JbContainer,
    JbMaterial,
    JbObject,
)
from jiko_bridge_houdini.scene.jb_scene_objects import JbSceneObjects
from jiko_bridge_houdini.utils.jb_utils_params import asset_cache_file, store_asset
from pxr import Sdf, Tf, Usd, UsdGeom, UsdShade


class JbSceneContainer(JbSceneObjects):
    """Houdini implementation of asset container operations."""

    def merge_duplicates_materials(self, material: JbMaterial) -> None:
        """Compose the unique material path and bind it to the asset's geometry."""
        asset = self.get_asset_data_from_container(material.GetPrim().GetStage())
        if asset is None:
            return
        container = self.asset_stage(asset)
        composed = UsdShade.Material.Get(container, material.GetPath())
        if self._has_models(container):
            geometry = container.GetPrimAtPath(self.geometry_path(self.container_root(container)))
            UsdShade.MaterialBindingAPI.Apply(geometry).Bind(composed)
        self._bind_imported_material(material)
        # Material-only imports do not pass through the model's finish_asset hook.
        self._save_layers()

    def _bind_imported_material(self, material: JbMaterial) -> None:
        """Reference the cached graph into models that used this material name."""
        prim = material.GetPrim()
        name = str(prim.GetMetadata("displayName") or prim.GetName())
        source_file = prim.GetStage().GetRootLayer().identifier
        for obj in self.walk(list(self._containers.values())):
            if not isinstance(obj, Usd.Prim) or not obj:
                continue
            if not (obj.IsA("Mesh") or obj.IsA("Subset")):
                continue
            original, _ = UsdShade.MaterialBindingAPI(obj).ComputeBoundMaterial()
            if not original:
                original = self._material_from_primvar(obj)
            if not original:
                continue
            original_name = str(
                original.GetPrim().GetMetadata("displayName") or original.GetPrim().GetName()
            )
            if re.sub(r"\.\d+$", "", original_name) != name:
                continue
            stage = obj.GetStage()
            scope = stage.GetDefaultPrim().GetPath().AppendChild(MATERIALS_PRIM)
            UsdGeom.Scope.Define(stage, scope)
            target = UsdShade.Material.Define(
                stage, scope.AppendChild(Tf.MakeValidIdentifier(name))
            )
            if target.GetPath() == material.GetPath() and any(
                layer.identifier == source_file for layer in stage.GetUsedLayers()
            ):
                continue
            try:
                reference = os.path.relpath(
                    source_file, os.path.dirname(stage.GetRootLayer().identifier)
                )
            except ValueError:  # Cache directories can be on different drives.
                reference = source_file
            target.GetPrim().GetReferences().AddReference(
                reference.replace("\\", "/"), prim.GetPath()
            )
            # USD instance proxies must be made editable before authoring a binding.
            path = obj.GetPath()
            for prefix in path.GetPrefixes():
                ancestor = stage.GetPrimAtPath(prefix)
                if ancestor and ancestor.IsInstance():
                    ancestor.SetInstanceable(False)
            UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath(path)).Bind(target)

    @staticmethod
    def asset_fields(asset: Mapping[str, Any]) -> dict[str, str]:
        """Identity of an asset as the plain strings a container prim stores."""
        return {key: str(asset[key]) for key in ASSET_FIELDS if asset.get(key)}

    @staticmethod
    def prim_name(source: str) -> str:
        """Prim name of one source file inside an asset container."""
        return Tf.MakeValidIdentifier(os.path.splitext(os.path.basename(source))[0])

    def asset_root(self, asset: AssetModel) -> str:
        """Root prim of one asset: the container every layer of that asset owns."""
        return f"/{Tf.MakeValidIdentifier(self.container_name(asset))}"

    def set_asset_data(self, container, asset, file=None) -> None:
        """Keep the asset identity on the container prim of its own layer."""
        fields = asset.to_dict()
        asset_type = file.asset_type if file is not None else asset.active_type
        if asset_type:
            fields["assetType"] = asset_type
        prim = self._ensure_prim(container, self.container_root(container))
        values = self.asset_fields(fields)
        if values:
            Usd.ModelAPI(prim).SetKind(ASSET_KIND)
        for key in ASSET_FIELDS:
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
        path = asset_cache_file(self.node, asset)
        if self.settings.override or not path or not os.path.isfile(path):
            return None
        container = self.asset_stage(asset)
        return container if self._has_models(container) else None

    def create_container(self, asset, file=None) -> JbContainer:
        store_asset(self.node, asset)
        container = self.asset_stage(asset)
        self.set_asset_data(container, asset, file)
        return container

    def get_asset_data_from_container(self, container) -> AssetModel | None:
        prim = container.GetPrimAtPath(self.container_root(container))
        fields: dict[str, str] = {}
        if prim:
            for key in ASSET_FIELDS:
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
        if not self.settings.override:
            return
        root = self.container_root(container)
        layer = container.GetRootLayer()
        layer.Clear()
        self._set_layer_metrics(layer)
        container.SetDefaultPrim(self._ensure_prim(container, root))

    def _has_models(self, container: JbContainer) -> bool:
        """Whether this container already holds geometry of any model."""
        geometry = self.geometry_path(self.container_root(container))
        prim = container.GetPrimAtPath(geometry)
        return bool(prim) and bool(prim.GetChildren())

    def asset_stage(self, asset: AssetModel, filename: str | None = None) -> JbContainer:
        """Open an asset layer through the shared cache and initialise its root.

        A filename selects a sibling layer, such as mtl.usd, and composes it
        into the main asset layer. Override clears each layer once per import.
        """
        path = asset_cache_file(self.node, asset)
        if path is None:
            store_asset(self.node, asset)
            path = asset_cache_file(self.node, asset)
        if not path:
            raise hou.NodeError(f"The asset has no cache file: {asset.asset_name!r}")
        if filename is not None:
            path = os.path.join(os.path.dirname(path), filename).replace("\\", "/")
        container = self._containers.get(path)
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
            if self.settings.override or not layer.rootPrims:
                layer.Clear()
                self._set_layer_metrics(layer)
            container = Usd.Stage.Open(layer)
            self._containers[path] = container
        prim = self._ensure_prim(container, self.asset_root(asset))
        if container.GetDefaultPrim() != prim:
            container.SetDefaultPrim(prim)
        self.set_asset_data(container, asset)
        if filename is not None:
            layer = self.asset_stage(asset).GetRootLayer()
            if filename not in layer.subLayerPaths:  # type: ignore[operator]
                layer.subLayerPaths.append(filename)
        return container
