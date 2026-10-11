"""Solo workflow shared by every Jiko Bridge DCC plugin."""

from abc import ABC
from logging import Logger
from typing import Generic

from ..contracts import (
    JbContainerT,
    JbMaterialT,
    JbMatrixT,
    JbObjectT,
    JbSceneABC,
    JbSettingsABC,
    JbSourceT,
)
from ..logger import get_logger


class JbAssetSoloABC(ABC, Generic[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]):
    """Base class for the solo command holding the shared solo workflow.

    The workflow reads the assets of the selection, keeps the history on the
    settings, and drives the scene's low-level container visibility itself.
    """

    scene_class: type[JbSceneABC[JbSourceT, JbMatrixT, JbContainerT, JbObjectT, JbMaterialT]]
    settings_class: type[JbSettingsABC[JbSourceT]]

    history_size = 5

    def __init__(self, source: JbSourceT):
        self.source = source
        self.scene = self.scene_class(source)

    @property
    def logger(self) -> Logger:
        """Logger of the concrete plugin module, so log lines stay traceable."""
        return get_logger(type(self).__module__)

    def solo(self) -> None:
        """Isolate the selection, or the previous selection when it is empty."""
        keys = self._solo_selection()
        if not keys:
            return
        wanted = set(keys)
        for container in self.scene.get_container_roots():
            asset = self.scene.read_asset(container)
            self.scene.set_container_visibility(
                container, asset is not None and asset.scene_key in wanted
            )
        self.scene.frame_geometry()

    def _solo_selection(self) -> list[str]:
        assets = (self.scene.read_asset(item) for item in self.scene.get_selection())
        keys = [asset.scene_key for asset in assets if asset is not None]
        settings = self.settings_class(self.source)
        if keys:
            self._remember(settings, keys)
            return keys
        return self._forget(settings)

    def _remember(self, settings: JbSettingsABC[JbSourceT], keys: list[str]) -> None:
        """Push a selection onto the history, ignoring a repeat of the newest entry."""
        entries = settings.load_solo()
        if entries and set(entries[0]) == set(keys):
            return
        settings.save_solo([keys, *entries][: self.history_size])

    def _forget(self, settings: JbSettingsABC[JbSourceT]) -> list[str]:
        """Drop the newest entry and return the one before it."""
        entries = settings.load_solo()
        if len(entries) < 2:
            return []
        settings.save_solo(entries[1:])
        return entries[1]
