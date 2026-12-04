"""USD scene base: the host object and the units it is authored in."""

from jiko_bridge_client import AssetModel, JbSettingsABC

from jiko_bridge_usd.jb_types import JbContainer
from jiko_bridge_usd.jb_types import JbSceneBase as JbSceneContract


class JbSceneBase(JbSceneContract):
    """USD scene holding the host object and the metric conventions of its host."""

    _containers: dict[AssetModel, JbContainer]

    def __init__(
        self,
        source,
        settings: JbSettingsABC,
        up_axis: str = "Y",
        meters_per_unit: float = 1.0,
    ):
        self._source = source
        self._up_axis = up_axis
        self._meters_per_unit = meters_per_unit
        self.settings = settings
        self._containers = {}

    @property
    def source(self):
        """The host object the scene is authored for, which the USD scene never inspects."""
        return self._source

    @property
    def up_axis(self) -> str:
        """Up axis the host scene is authored in."""
        return self._up_axis

    @property
    def meters_per_unit(self) -> float:
        """Metres in one unit of the host scene."""
        return self._meters_per_unit
