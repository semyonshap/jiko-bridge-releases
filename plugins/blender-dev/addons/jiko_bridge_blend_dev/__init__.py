"""
Jiko Bridge (dev) - load editable sources from this checkout.
Enable only this addon or the bundled one, never both.
"""

import sys
from pathlib import Path

PACKAGES_ROOT = Path(__file__).resolve().parents[4] / "packages"
SOURCE_ROOT = PACKAGES_ROOT / "jiko-bridge-blend"

for name in ("jiko-bridge-blend", "jiko-bridge-client"):
    source = PACKAGES_ROOT / name
    if not source.is_dir():
        raise RuntimeError(f"Jiko Bridge source directory not found: {source}")
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))

_loaded = sys.modules.get("jiko_bridge_blend")
_loaded_root = Path(getattr(_loaded, "__file__", "") or "").resolve().parent.parent
if _loaded is not None and _loaded_root != SOURCE_ROOT:
    raise RuntimeError(
        "Jiko Bridge is already loaded. Enable only the development addon."
    )

bl_info = {
    "name": "Jiko Bridge (dev)",
    "author": "JIKO",
    "version": (1, 0),
    "blender": (5, 0, 1),
    "location": "View3D > Sidebar > Jiko Bridge",
    "description": "Jiko Bridge development build driven by editable sources",
    "category": "3D View",
    "doc_url": "https://with-jiko.com",
    "tracker_url": "https://t.me/withjiko",
}

from .jb_development import register as register  # noqa: E402
from .jb_development import unregister as unregister  # noqa: E402
