"""Asset preview workflow shared by every Jiko Bridge DCC plugin."""

import os

from ..contracts.jb_scene import JbContainerT, JbMaterialT, JbMatrixT, JbObjectT
from ..contracts.jb_settings import JbSourceT
from ..models import AssetFile
from .jb_asset_base import JbAssetBase


class JbAssetPreviewABC(
    JbAssetBase[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
):
    """Base class for the preview command holding the shared capture workflow.

    The viewport capture of the scene becomes the preview file of the asset the
    selection stands for, so the framing stays in the hands of the user.
    """

    def preview_message(self) -> str:
        """Return a confirmation message naming the asset the preview belongs to."""
        asset = self.selected_asset()
        if asset is None:
            return "No assets found in the selection."
        return f"Store the current view as the preview?\n{asset.pack_name} / {asset.asset_name}"

    def preview_asset(self) -> None:
        """Capture the current view and store it as the preview of the selected asset."""
        asset = self.selected_asset()
        if asset is None:
            self.logger.warning("No assets found in the selection.")
            return

        path = self.scene.capture_viewport()
        if path is None:
            return

        asset.files = [AssetFile(filepath=path)]
        asset.asset_type = None
        if self.api.update_asset(asset) is None:
            self.logger.warning("Failed to upload the preview: %s", asset.scene_key)

        try:
            os.remove(path)
        except OSError:
            self.logger.warning("Cannot remove the temporary preview: %s", path)
