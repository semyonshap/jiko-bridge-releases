"""Dev only: put the plugin sources of the repo on the Python path at startup."""

import os
import sys

PACKAGES = r"C:\Users\Semyon\Documents\projects\jiko-bridge-releases\packages"

for name in ("jiko-bridge-houdini", "jiko-bridge-usd", "jiko-bridge-client"):
    path = os.path.join(PACKAGES, name)
    if os.path.isdir(path) and path not in sys.path:
        sys.path.insert(0, path)

from jiko_bridge_houdini.jb_shortcuts import register_shortcuts

register_shortcuts()
