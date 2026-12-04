"""Asset export workflow shared by every Jiko Bridge DCC plugin."""

from pathlib import Path

from ..contracts.jb_scene import JbContainerT, JbMaterialT, JbMatrixT, JbObjectT
from ..contracts.jb_settings import JbSourceT
from ..messages import format_asset_names
from ..models import AssetFile, AssetModel
from .jb_asset_base import JbAssetBase


class JbAssetExporterABC(
    JbAssetBase[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
):
    """Base class for asset exporters holding the shared export workflow.

    As in the importer, the source document is constructor-only and the plugin
    only names the collaborators the workflow needs.
    """

    def export_asset(self) -> None:
        """Exports an asset from the scene into Jiko Bridge."""
        containers, objects, _, _ = self.scene.collect_selection()
        if containers:
            for container in containers:
                self._update_asset(container)
        elif objects:
            self._create_new_asset(objects)
        else:
            self._export_project()

    def export_message(self) -> str:
        """Return a confirmation message based on the current selection and asset containers."""
        containers, objects, _, _ = self.scene.collect_selection()
        if containers:
            assets = [self.scene.read_asset(container) for container in containers]
            return f"Update existing assets?\n{format_asset_names(assets)}"

        if objects:
            return (
                "No asset containers found in selection. "
                f"Create new asset with {len(objects)} object(s)?"
            )

        return "Export project."

    def _update_asset(self, container: JbContainerT) -> None:
        asset_model = self.scene.read_asset(container)
        if not asset_model:
            self.logger.error("Invalid asset information")
            return

        asset = self.api.get_asset(asset_model)
        if not asset or not asset.files or not asset.pack_name or not asset.asset_name:
            self.logger.error("Failed to fetch asset '%s'.", asset_model.asset_name)
            return

        file = next(iter(asset.files))
        if not file.filepath:
            self.logger.error(
                "Filepath missing for asset '%s'. Cannot export.",
                asset_model.asset_name,
            )
            return

        ext = Path(file.filepath.lower()).suffix.lstrip(".")
        if not ext:
            self.logger.error(
                "Unable to determine export extension from filepath '%s' for '%s'.",
                file.filepath,
                asset_model.asset_name,
            )
            return

        objects = self.scene.get_children(container)
        if not objects:
            self.logger.error(
                "No objects found in container for asset '%s'. Cannot export.",
                asset_model.asset_name,
            )
            return
        exported = self.scene.export_with_temp(objects, ext)

        if not exported:
            return

        filepath, meters = exported

        properties = AssetModel.build_properties(
            metersPerUnit=meters, upAxis=self.scene.up_axis
        )

        asset.files = [
            AssetFile(
                filepath=filepath,
                asset_type=file.asset_type,
                bridge_type=file.bridge_type,
                properties=properties,
            )
        ]

        self.api.update_asset(asset)

    def _create_new_asset(self, objects: list[JbObjectT]) -> None:
        fmt = self.settings.get_export_format()

        exported = self.scene.export_with_temp(objects, fmt)
        if not exported:
            self.logger.error("Export failed.")
            return

        filepath, meters = exported

        properties = AssetModel.build_properties(
            metersPerUnit=meters, upAxis=self.scene.up_axis
        )

        asset = self.api.create_asset(
            AssetModel(files=[AssetFile(filepath=filepath, properties=properties)])
        )

        if not asset or not asset.files:
            self.logger.error("No asset found for filepath '%s'", filepath)
            return

        for file in asset.files:
            container = self.scene.create_container(asset, file)
            self.scene.move_objects_to_container(objects, container)
            self.logger.info(
                "Asset '%s' created with type '%s'.", asset.asset_name, file.asset_type
            )

    def _export_project(self) -> None:
        if filepath := self.scene.get_project_filepath():
            self.api.create_asset(AssetModel(files=[AssetFile(filepath=filepath)]))
