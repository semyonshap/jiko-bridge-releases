"""Asset instancing workflow shared by every Jiko Bridge DCC plugin."""

from ..contracts.jb_scene import JbContainerT, JbMaterialT, JbMatrixT, JbObjectT
from ..contracts.jb_settings import JbSettingsABC, JbSourceT
from ..models import AssetModel
from .jb_asset_base import JbAssetBase
from .jb_asset_importer import JbAssetImporterABC


class JbAssetInstanceABC(
    JbAssetBase[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
):
    """Base class for the instance command holding the shared instance workflow.

    The active asset is instanced at the project root when nothing is selected,
    inside every selected container, or in place of every selected instance.
    The container of the asset is imported first when the scene does not have it.
    """

    importer_class: type[
        JbAssetImporterABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
    ]

    def __init__(
        self,
        source: JbSourceT,
        settings: JbSettingsABC[JbSourceT],
    ):
        super().__init__(source, settings)
        self.asset_import = self.importer_class(source, self.settings)

    def instance_asset(self) -> None:
        """Instance the active asset at the root, inside containers or over instances."""
        asset = self.api.get_active_asset()
        if asset is None:
            self.logger.warning("No active asset in Jiko Bridge.")
            return

        if not asset.files_of("model"):
            self.logger.warning("Active asset has no models: %s", asset.scene_key)
            return

        container = self._resolve_container(asset)
        if container is None:
            self.logger.warning("Asset container is missing: %s", asset.scene_key)
            return

        containers, _, _, instances = self.scene.collect_selection()
        if instances:
            for instance in instances:
                self.scene.replace_instance(instance, container, asset)
        elif containers:
            for parent in containers:
                if not self.scene.is_equal_container(container, parent):
                    self.scene.create_instance(container, asset, parent=parent)
        else:
            self.scene.create_instance(container, asset)

    def instance_message(self) -> str:
        """Return a confirmation message based on the active asset and selection."""
        asset = self.api.get_active_asset()
        if asset is None:
            return "No active asset in Jiko Bridge."

        containers, _, _, instances = self.scene.collect_selection()
        if instances:
            return f"Replace {len(instances)} instance(s) with '{asset.asset_name}'?"
        if containers:
            return f"Instance '{asset.asset_name}' in {len(containers)} container(s)?"
        return f"Create instance of '{asset.asset_name}' at the project root?"

    def _resolve_container(self, asset: AssetModel) -> JbContainerT | None:
        """Return the container of an asset, importing the asset when the scene lacks it."""
        container = self.scene.get_container(asset)
        if container is not None:
            return container

        self.asset_import.import_assets([asset])
        return self.scene.get_container(asset)
