"""Houdini type aliases."""

from typing import TypeAlias

import hou
from pxr import Usd

from jiko_bridge_client import (
    JbAssetExporterABC,
    JbAssetImporterABC,
    JbAssetPreviewABC,
    JbAssetSelectABC,
    JbAssetSoloABC,
    JbMaterialImporterABC,
    JbSceneABC,
    JbSettingsABC,
)

JbObject: TypeAlias = Usd.Prim
JbContainer: TypeAlias = Usd.Stage
JbSource: TypeAlias = hou.LopNode
JbMatrix: TypeAlias = hou.Matrix4
JbMaterial: TypeAlias = Usd.Prim

JbData: TypeAlias = JbContainer | JbObject | JbMaterial

JbSceneBase: TypeAlias = JbSceneABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]

JbAssetImporterBase: TypeAlias = JbAssetImporterABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]
JbAssetExporterBase: TypeAlias = JbAssetExporterABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]
JbAssetSoloBase: TypeAlias = JbAssetSoloABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]
JbAssetPreviewBase: TypeAlias = JbAssetPreviewABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]
JbAssetSelectBase: TypeAlias = JbAssetSelectABC[
    JbSource, JbMatrix, JbContainer, JbObject, JbMaterial
]
JbMaterialImporterBase: TypeAlias = JbMaterialImporterABC[JbSource, JbMaterial]
JbSettingsBase: TypeAlias = JbSettingsABC[JbSource]
