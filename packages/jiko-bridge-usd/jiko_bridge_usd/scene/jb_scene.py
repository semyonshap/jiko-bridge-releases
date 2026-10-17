"""USD scene composed from the shared containers and instances."""

from jiko_bridge_usd.scene.jb_scene_instance import JbSceneInstance


class JbScene(JbSceneInstance):
    """USD scene base a host extends with its own stage and file operations."""
