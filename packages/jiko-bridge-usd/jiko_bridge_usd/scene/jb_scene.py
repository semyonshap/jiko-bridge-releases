"""USD scene composed from the shared containers and instances."""

from jiko_bridge_client import JbSettingsABC
from jiko_bridge_usd.scene.jb_scene_instance import JbSceneInstance


class JbScene(JbSceneInstance):
    """USD scene a host composes: it owns the cache containers and the stage source."""

    def __init__(self, source, settings: JbSettingsABC):
        self._source = source
        self.settings = settings
        self._containers = {}

    @property
    def source(self):
        """The host object the scene is authored for."""
        return self._source

    @property
    def up_axis(self) -> str:
        """Up axis the scene writes into exported files."""
        return "Y"
