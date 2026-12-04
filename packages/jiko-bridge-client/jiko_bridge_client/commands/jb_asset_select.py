"""Asset selection workflow shared by every Jiko Bridge DCC plugin."""

from ..contracts.jb_scene import JbContainerT, JbMaterialT, JbMatrixT, JbObjectT
from ..contracts.jb_settings import JbSourceT
from .jb_asset_base import JbAssetBase


class JbAssetSelectABC(
    JbAssetBase[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
):
    """Base class for the select command holding the shared selection workflow.

    The assets of the selected containers, instances or their children are made
    active in Jiko Bridge through the API.
    """

    def select_asset(self) -> None:
        """Make the asset of the first selected scene data active in Jiko Bridge."""
        asset = self.selected_asset()
        if asset is None:
            self.logger.warning("No assets found in the selection.")
            return

        if self.api.select_asset(asset) is None:
            self.logger.warning("Failed to select asset: %s", asset.scene_key)
