"""Dev only: put the plugin sources of the repo on the Python path at startup."""

import os
import sys

PACKAGES = r"C:\Users\Semyon\Documents\projects\jiko-bridge-releases\packages"

for name in ("jiko-bridge-houdini", "jiko-bridge-usd", "jiko-bridge-client"):
    path = os.path.join(PACKAGES, name)
    if os.path.isdir(path) and path not in sys.path:
        sys.path.insert(0, path)

print("[jiko-bridge-dev] sources:", [p for p in sys.path if p.startswith(PACKAGES)])

import hou
import jiko_bridge_houdini

jiko_bridge_houdini.register_shortcuts()
print(
    "[jiko-bridge-dev] hotkeys:",
    hou.hotkeys.assignments("h.pane.wsheet", "h.pane.wsheet.radial:jiko_bridge"),
)
