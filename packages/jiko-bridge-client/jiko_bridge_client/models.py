"""
Data models shared by every Jiko Bridge integration.
Code by Semyon Shapoval, 2026
"""

import re
from dataclasses import dataclass, field
from typing import Any, ClassVar, Dict, List, Optional, Tuple, TypedDict, Union

# One scalar of a property; the kinds a property value can hold.
PropertyPrimitive = Union[str, float, bool]
# Value of one asset property: a scalar or a list of scalars, never an object.
PropertyValue = Union[PropertyPrimitive, List[PropertyPrimitive]]


@dataclass
class AssetFile:
    """Represents a file associated with an asset."""

    filepath: Optional[str] = None
    asset_type: Optional[str] = None
    bridge_type: Optional[str] = None
    properties: Optional[Dict[str, PropertyValue]] = None

    @classmethod
    def from_dict(cls, data: dict) -> "AssetFile":
        """Create an AssetFile instance from a dictionary."""
        return cls(
            filepath=data.get("filepath", None),
            asset_type=data.get("assetType", None),
            bridge_type=data.get("bridgeType", None),
            properties=data.get("properties", None),
        )

    def to_dict(self) -> dict:
        """Convert the AssetFile instance to a dictionary."""
        result: Dict[str, Any] = {}
        if self.filepath:
            result["filepath"] = self.filepath
        if self.asset_type:
            result["assetType"] = self.asset_type
        if self.bridge_type:
            result["bridgeType"] = self.bridge_type
        if self.properties:
            result["properties"] = self.properties

        return result


@dataclass
class AssetModel:
    """Represents a complete asset with its metadata and associated files."""

    asset_fields: ClassVar[Tuple[str, ...]] = (
        "vaultName",
        "packName",
        "assetName",
        "assetType",
    )

    vault_name: Optional[str] = None
    pack_name: Optional[str] = None
    asset_name: Optional[str] = None
    active_type: Optional[str] = field(default=None, compare=False)
    files: List[AssetFile] = field(default_factory=list, compare=False)
    properties: Dict[str, PropertyValue] = field(default_factory=dict, compare=False)

    @staticmethod
    def build_properties(**properties: Optional[PropertyValue]) -> Dict[str, PropertyValue]:
        """Build file properties, dropping the values a DCC did not provide."""
        return {key: value for key, value in properties.items() if value is not None}

    @staticmethod
    def file_meters_per_unit(file: AssetFile) -> float:
        """Metres in one unit of a file, read off its exported properties."""
        meters = (file.properties or {}).get("metersPerUnit")
        if isinstance(meters, (int, float)) and not isinstance(meters, bool) and meters > 0:
            return float(meters)
        return 1.0

    @staticmethod
    def file_up_axis(file: AssetFile) -> Optional[str]:
        """Up axis a file declares, normalized to X, Y or Z; None when it declares none."""
        axis = (file.properties or {}).get("upAxis")
        if not isinstance(axis, str):
            return None

        return next((letter for letter in axis.upper() if letter in "XYZ"), None)

    def __hash__(self) -> int:
        return hash((self.vault_name, self.pack_name, self.asset_name))

    @property
    def scene_key(self) -> str:
        """Pack and asset name, the key an asset is known by in the scene."""
        return f"{self.pack_name}__{self.asset_name}"

    def files_of(self, bridge_type: str) -> List[AssetFile]:
        """The files of one bridge type, models or materials."""
        return [file for file in self.files if file.bridge_type == bridge_type]

    @classmethod
    def from_string(cls, value: str) -> Optional["AssetModel"]:
        """Parse packName / assetName from a placeholder object/tag name."""
        normalized = re.sub(r"\.\d+$", "", value)
        pattern = re.compile(r"(?P<pack>.+?)__(?P<asset>.+?)$")
        legacy = re.compile(r"(?P<pack>.+?)_pack_(?P<asset>.+?)_asset$")
        for candidate in (pattern, legacy):
            m = candidate.match(normalized)
            if m:
                return cls(
                    pack_name=m.group("pack"),
                    asset_name=m.group("asset"),
                )
        return None

    @classmethod
    def from_container_fields(
        cls,
        pack_name: Optional[str],
        asset_name: Optional[str],
        active_type: Optional[str] = None,
        vault_name: Optional[str] = None,
    ) -> Optional["AssetModel"]:
        """Build an asset from the fields a container stores, or None if incomplete."""
        if not (pack_name and asset_name):
            return None
        return cls(
            pack_name=pack_name,
            asset_name=asset_name,
            active_type=active_type,
            vault_name=vault_name,
        )

    @classmethod
    def from_dict(cls, data: dict) -> "AssetModel":
        """Create an AssetModel instance from a dictionary."""
        return cls(
            vault_name=data.get("vaultName"),
            pack_name=data.get("packName"),
            asset_name=data.get("assetName"),
            files=[AssetFile.from_dict(f) for f in data.get("files", [])],
            properties=data.get("properties") or {},
        )

    def to_dict(self) -> dict:
        """Convert the AssetModel instance to a dictionary."""
        result: Dict[str, Any] = {}

        files = list(self.files)
        if self.active_type:
            files.append(AssetFile(asset_type=self.active_type))

        if self.vault_name:
            result["vaultName"] = self.vault_name
        if self.pack_name:
            result["packName"] = self.pack_name
        if self.asset_name:
            result["assetName"] = self.asset_name
        if files:
            result["files"] = [f.to_dict() for f in files]
        if self.properties:
            result["properties"] = self.properties
        return result


class JbPlaceholderInfo(TypedDict):
    """Represents information about a placeholder object."""

    asset: AssetModel
    transform: Any
