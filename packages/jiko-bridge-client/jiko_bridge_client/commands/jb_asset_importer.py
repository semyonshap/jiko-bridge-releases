"""Asset import workflow shared by every Jiko Bridge DCC plugin."""

from abc import ABC
from logging import Logger
from typing import Generic, List, cast

from ..api import JbAPI
from ..contracts.jb_scene import (
    JbContainerT,
    JbMaterialT,
    JbMatrixT,
    JbObjectT,
    JbSceneABC,
)
from ..contracts.jb_settings import JbSettingsABC, JbSourceT
from ..logger import get_logger
from ..models import AssetFile, AssetModel


class JbAssetImporterABC(ABC, Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]):
    """Base class for asset importers holding the shared import workflow."""

    scene_class: type[JbSceneABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]]
    settings_class: type[JbSettingsABC[JbSourceT]]

    def __init__(self, source: JbSourceT):
        self.source = source
        self.api = JbAPI()

        self.scene = self.scene_class(source)
        self.materials = self.scene.materials
        self.settings = self.settings_class(source)

        self._resolved: dict[str, AssetModel | None] = {}
        self._containers: dict[str, JbContainerT] = {}
        self._materials: dict[str, JbMaterialT | None] = {}

    @property
    def logger(self) -> Logger:
        """Logger of the concrete plugin module, so log lines stay traceable."""
        return get_logger(type(self).__module__)

    def import_assets(self, assets: list[AssetModel] | None = None) -> None:
        """Import the given assets, or the collected ones when nothing is passed."""
        self._resolved = {}
        self._containers = {}
        self._materials = {}
        self.scene.messages.clear()
        for asset in self._collect_assets() if assets is None else assets:
            self._import_asset(asset)
        self.scene.report_messages()

    def _import_asset(self, asset: AssetModel) -> None:
        """Import one asset in order: its models, its materials, then their bindings."""
        if asset.scene_key in self._containers or asset.scene_key in self._materials:
            return
        self._import_models(asset)
        self._import_materials(asset)
        self.scene.finish_asset(asset)

    def import_message(self) -> str:
        """Return a confirmation message based on the current selection."""
        materials, containers = self._collect_data()
        if materials:
            header = "Import assets for materials?"
            names = [self.materials.get_material_name(material) for material in materials]
        elif containers:
            header = "Reimport assets?"
            names = [
                asset.asset_name
                for asset in (self.scene.read_asset(container) for container in containers)
                if asset is not None
            ]
        else:
            return "Import active asset from Jiko Bridge."
        found = [name for name in names if name]
        more = f" and {len(found) - 2} more..." if len(found) > 2 else ""
        return f"{header}\n{', '.join(found[:2])}{more}"

    def _collect_data(
        self, objects: list[JbObjectT] | None = None
    ) -> tuple[list[JbMaterialT], list[JbContainerT]]:
        if objects is None:
            objects = cast(List[JbObjectT], self.scene.get_selection())
        return (
            self.scene.get_materials_from_objects(objects),
            self.scene.get_containers_from_objects(objects),
        )

    def _collect_assets(self, objects: list[JbObjectT] | None = None) -> list[AssetModel]:
        assets: list[AssetModel] = []
        materials, containers = self._collect_data(objects)
        if materials:
            for material in materials:
                name = self.materials.get_material_name(material)
                if not name:
                    continue
                asset = self._resolve_asset(name)
                if asset is None:
                    continue
                assets.append(asset)
                self.scene.prepare_material(material, asset)
        elif objects is not None:
            return assets
        elif containers:
            for container in containers:
                asset = self._asset_from_container(container)
                if asset:
                    assets.append(asset)
        else:
            asset = self.api.get_active_asset()
            if asset:
                assets.append(asset)
        return assets

    def _asset_from_container(self, container: JbContainerT) -> AssetModel | None:
        """Re-read the asset of a container that is about to be imported into."""
        asset_model = self.scene.read_asset(container)
        if not asset_model:
            return None
        asset_model.active_type = None
        return self.api.get_asset(asset_model)

    def _import_models(self, asset: AssetModel) -> None:
        """Load the model files of one asset, rebuilding the container it already has."""
        files = asset.files_of("model")
        if not files:
            return
        container = self.scene.get_container(asset)
        if container is not None:
            self.scene.clear_container(container)
        self._import_container(asset, files)

    def _import_container(self, asset: AssetModel, files: list[AssetFile]) -> JbContainerT:
        """Create the container of an asset, load its files and resolve its placeholders."""
        container = self.scene.create_container(asset, files[0])
        for file in files:
            if self.scene.get_container(asset) is None:
                self.scene.import_with_temp(file, container)
        self._containers[asset.scene_key] = container
        self._convert_container(container)
        return container

    def _import_materials(self, asset: AssetModel) -> None:
        """Import the material files of one asset into the material of that asset."""
        for file in asset.files_of("material"):
            self._import_material(asset, file)

    def _import_material(self, asset: AssetModel, file: AssetFile) -> None:
        """Import one material file into the material of its asset."""
        material = self.materials.import_material(asset, file)
        self._materials[asset.scene_key] = material

    def _convert_container(self, container: JbContainerT) -> None:
        """Replace the placeholders of one container, importing what they ask for."""
        objects = cast(List[JbObjectT], self.scene.walk([container]))
        placeholders = [(obj, self.scene.get_names_from_placeholder(obj)) for obj in objects]
        for obj, names in placeholders:
            if not names:
                continue
            asset_model = None
            for name in names:
                asset_model = self._resolve_asset(name, search=False)
                if asset_model:
                    break
            if asset_model is None:
                continue
            self._resolve_placeholder(obj, container, asset_model)
        self.scene.cleanup_container(container)
        if self.settings.get_import_with_materials():
            for asset in self._collect_assets(objects):
                if self.settings.get_override() or self._resolve_container(asset) is None:
                    self._import_asset(asset)

    def _resolve_asset(self, name: str, search: bool = True) -> AssetModel | None:
        """Resolve an asset by bundled name or by search, caching misses too."""
        parsed = AssetModel.from_string(name)
        key = parsed.scene_key if parsed else name
        if key in self._resolved:
            return self._resolved[key]
        if parsed is None and not search:
            return None
        asset = self.api.get_asset(parsed) if parsed else None

        if asset is None and (search or parsed):
            asset = self.api.get_asset_by_search(name)
        self._resolved[key] = asset
        return asset

    def _resolve_container(self, asset: AssetModel) -> JbContainerT | None:
        """Container of one asset, looked up once and remembered for the running import."""
        if asset.scene_key not in self._containers:
            container = self.scene.get_container(asset)
            if container is None:
                return None
            self._containers[asset.scene_key] = container
        return self._containers[asset.scene_key]

    def _resolve_placeholder(
        self, obj: JbObjectT, container: JbContainerT, asset_model: AssetModel
    ) -> None:
        """Instance the asset a placeholder asks for, importing it when it is missing."""
        if not asset_model.files_of("model"):
            return
        if self.settings.get_override() or self._resolve_container(asset_model) is None:
            self._import_asset(asset_model)
        asset_container = self._containers.get(asset_model.scene_key)
        if asset_container is None or self.scene.is_equal_container(asset_container, container):
            return
        self.scene.create_instance(
            asset_container,
            asset_model,
            parent=container,
            source=obj,
        )
        self.scene.remove_object(obj)
