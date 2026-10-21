"""User-facing message formatting shared by every Jiko Bridge DCC plugin."""

from typing import Iterable, Optional

from .models import AssetModel

# Names shown before the rest are collapsed into a counter.
MESSAGE_NAME_LIMIT = 2


def format_asset_names(items: Iterable[Optional[AssetModel] | str]) -> str:
    """Join the names of assets, collapsing the rest into a counter past the limit."""
    names = [item.asset_name if isinstance(item, AssetModel) else item for item in items]
    found = [name for name in names if name]
    if len(found) > MESSAGE_NAME_LIMIT:
        return (
            f"{', '.join(found[:MESSAGE_NAME_LIMIT])} and {len(found) - MESSAGE_NAME_LIMIT} more..."
        )
    return ", ".join(found)
