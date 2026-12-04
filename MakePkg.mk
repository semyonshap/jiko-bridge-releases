PKG_PATHS := $(patsubst %/pyproject.toml,%,$(wildcard packages/*/pyproject.toml))

-include $(wildcard packages/*/package.mk)

PKG_PACKAGE_TARGETS := $(foreach mk,$(wildcard packages/*/package.mk),package-$(notdir $(dir $(mk))))

.PHONY: pkg pkg-package pkg-package-c4d pkg-package-blend pkg-package-houdini $(PKG_PACKAGE_TARGETS)

pkg-c4d: ## Bundle the Cinema 4D plugin
	uv run packages/jiko-bundler/bundle.py \
		packages/jiko-bridge-c4d/jiko_bridge_c4d/__init__.py \
		-I packages/jiko-bridge-c4d \
		-I packages/jiko-bridge-client \
		--external c4d \
		--external maxon \
		-o out/cinema4d/jiko_bridge_c4d.pyp

pkg-blend: ## Bundle the Blender addon
<<<<<<< Updated upstream
	$(PYTHON) -m jiko_bundler \
=======
	uv run packages/jiko-bundler/bundle.py \
>>>>>>> Stashed changes
		packages/jiko-bridge-blend/jiko_bridge_blend/__init__.py \
		-I packages/jiko-bridge-blend \
		-I packages/jiko-bridge-client \
		--external bpy \
		--external bmesh \
		--external mathutils \
		--external addon_utils \
		-o out/blender/jiko_bridge_blend.py

pkg-houdini: ## Bundle the Houdini HDA PythonModule
<<<<<<< Updated upstream
	$(PYTHON) -m jiko_bundler \
=======
	uv run packages/jiko-bundler/bundle.py \
>>>>>>> Stashed changes
		packages/jiko-bridge-houdini/jiko_bridge_houdini/__init__.py \
		-I packages/jiko-bridge-houdini \
		-I packages/jiko-bridge-client \
		-I packages/jiko-bridge-usd \
		--external hou \
		--external pxr \
		--external loputils \
		-o out/houdini/jiko_bridge_houdini.py

pkg-bundle: pkg-c4d pkg-blend pkg-houdini format $(PKG_PACKAGE_TARGETS) ## Bundle distributable artifacts for every plugin
