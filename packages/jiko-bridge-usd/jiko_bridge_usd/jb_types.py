"""USD type aliases used by the shared scene layer."""

from typing import Any, TypeAlias

from pxr import Usd

from jiko_bridge_client import JbMaterialImporterABC, JbSceneInstancesABC

JbObject: TypeAlias = Usd.Prim
JbContainer: TypeAlias = Usd.Stage
JbMaterial: TypeAlias = Usd.Prim

JbData: TypeAlias = JbContainer | JbObject | JbMaterial

JbSceneBase: TypeAlias = JbSceneInstancesABC[Any, Any, Usd.Stage, Usd.Prim, Usd.Prim]
JbMaterialImporterBase: TypeAlias = JbMaterialImporterABC[Any, Usd.Prim]
