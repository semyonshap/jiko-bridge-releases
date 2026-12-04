"""
Jiko Bridge client.

Shared models, HTTP API client and integration contracts used by every
Jiko Bridge DCC plugin (Blender, Cinema 4D, Maya, Houdini).

    from jiko_bridge_client import JbAPI, AssetModel, AssetFile

Code by Semyon Shapoval, 2026
"""

from .api import DEFAULT_PORT, JbAPI
from .commands import (
    JbAssetExporterABC,
    JbAssetImporterABC,
    JbAssetInstanceABC,
    JbAssetPreviewABC,
    JbAssetSelectABC,
    JbAssetSoloABC,
)
from .contracts.jb_scene import (
    JbContainerT,
    JbExportResult,
    JbMaterialImporterABC,
    JbMaterialT,
    JbMatrixT,
    JbObjectT,
    JbSceneABC,
    JbSceneBaseABC,
    JbSceneContainersABC,
    JbSceneFileABC,
    JbSceneHostABC,
    JbSceneInstancesABC,
    JbSceneObjectsABC,
    JbSceneViewportABC,
    JbSourceT,
)
from .contracts.jb_settings import JbSettingsABC, JbSettingsPlain
from .logger import JB_ENV, get_logger, log_not_implemented
from .messages import format_asset_names
from .models import AssetFile, AssetModel, JbPlaceholderInfo, PropertyValue
from .trace import TRACE, Traced, configure, traced

__version__ = "1.0.0"

__all__ = [
    # release
    "__version__",
    # models
    "AssetFile",
    "AssetModel",
    "PropertyValue",
    # client
    "JbAPI",
    "DEFAULT_PORT",
    # logging
    "get_logger",
    "log_not_implemented",
    "JB_ENV",
    # tracing
    "TRACE",
    "Traced",
    "traced",
    "configure",
    # messages
    "format_asset_names",
    # contracts
    "JbSceneABC",
    "JbSceneBaseABC",
    "JbSceneViewportABC",
    "JbSceneObjectsABC",
    "JbSceneContainersABC",
    "JbSceneInstancesABC",
    "JbSceneHostABC",
    "JbSceneFileABC",
    "JbExportResult",
    "JbMaterialImporterABC",
    "JbSettingsABC",
    "JbSettingsPlain",
    # commands
    "JbAssetImporterABC",
    "JbAssetExporterABC",
    "JbAssetInstanceABC",
    "JbAssetPreviewABC",
    "JbAssetSelectABC",
    "JbAssetSoloABC",
    "JbPlaceholderInfo",
    # DCC-supplied type parameters
    "JbSourceT",
    "JbMatrixT",
    "JbContainerT",
    "JbObjectT",
    "JbMaterialT",
]
