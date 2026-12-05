"""Shared by the plugin startup hooks: put the plugin sources of the repo on the path."""

import os
import sys

PACKAGES = os.path.normpath(
    os.path.join(os.environ["JIKO_BRIDGE"], os.pardir, os.pardir, "packages")
)

for name in ("jiko-bridge-houdini", "jiko-bridge-usd", "jiko-bridge-client"):
    path = os.path.join(PACKAGES, name)
    if path not in sys.path:
        if not os.path.isdir(path):
            print(f"jiko_bridge: missing package dir {path}")
        sys.path.insert(0, path)
