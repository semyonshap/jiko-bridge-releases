"""USD scene composed from the shared containers and instances."""

from jiko_bridge_usd.scene.jb_scene_instance import JbSceneInstance


class JbScene(JbSceneInstance):
    """USD scene a host composes: it owns the cache containers and the host it is authored for."""

    def get_selection(self) -> list:
        """The shared USD scene has no viewport, the host scene supplies the selection."""
        return []
