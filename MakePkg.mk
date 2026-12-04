PKG_PATHS := $(patsubst %/pyproject.toml,%,$(wildcard packages/*/pyproject.toml))

-include $(wildcard packages/*/package.mk)

PKG_PACKAGE_TARGETS := $(foreach mk,$(wildcard packages/*/package.mk),package-$(notdir $(dir $(mk))))

.PHONY: pkg pkg-install pkg-package pkg-package-c4d pkg-package-blend pkg-package-houdini $(PKG_PACKAGE_TARGETS)

pkg-install: ## Install every package in packages/ into the venv (editable)
	$(PIP) install $(foreach pkg,$(PKG_PATHS),-e $(pkg))


pkg-c4d: ## Bundle the Cinema 4D plugin
	$(PYTHON) packages/jiko-bundler/bundle.py packages/jiko-bridge-c4d/jiko_bridge_c4d/entry.py \
		-I packages/jiko-bridge-c4d \
		-I packages/jiko-bridge-client \
		--external c4d \
		--external maxon \
		-o out/cinema4d/jiko_bridge_c4d.pyp

pkg-blend: ## Bundle the Blender addon
	$(PYTHON) packages/jiko-bundler/bundle.py packages/jiko-bridge-blend/jiko_bridge_blend/entry.py \
		-I packages/jiko-bridge-blend \
		-I packages/jiko-bridge-client \
		--external bpy \
		--external bmesh \
		--external mathutils \
		--external addon_utils \
		-o out/blender/jiko_bridge_blend.py

pkg-houdini: ## Bundle the Houdini HDA PythonModule
	$(PYTHON) packages/jiko-bundler/bundle.py \
		packages/jiko-bridge-houdini/jiko_bridge_houdini/entry.py \
		-I packages/jiko-bridge-houdini \
		-I packages/jiko-bridge-client \
		-I packages/jiko-bridge-usd \
		--external hou \
		--external pxr \
		--external loputils \
		-o out/houdini/jiko_bridge_houdini.py

pkg-bundle: pkg-c4d pkg-blend pkg-houdini format $(PKG_PACKAGE_TARGETS) ## Bundle distributable artifacts for every plugin
