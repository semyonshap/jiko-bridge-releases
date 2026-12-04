"""Shared base of the asset commands: scene, settings, API client and logger."""

from abc import ABC
from logging import Logger
from typing import Generic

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
from ..models import AssetModel
from ..trace import Traced


class JbAssetBase(
    ABC,
    Traced,
    Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT],
):
    """Holds the collaborators every asset command of a DCC plugin needs."""

    scene_class: type[
        JbSceneABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]
    ]
    settings_class: type[JbSettingsABC[JbSourceT]]

    def __init__(
        self,
        source: JbSourceT,
        settings: JbSettingsABC[JbSourceT],
    ):
        self.source = source
        self.api = JbAPI()

        self.scene = self.scene_class(source)
        self.settings = settings

    @property
    def logger(self) -> Logger:
        """Logger of the concrete plugin module, so log lines stay traceable."""
        return get_logger(type(self).__module__)

    def selected_asset(self) -> AssetModel | None:
        """Return the asset the current scene selection stands for, if any."""
        for item in self.scene.get_selection():
            asset = self.scene.read_asset(item)
            if asset is not None:
                return asset
        return None
