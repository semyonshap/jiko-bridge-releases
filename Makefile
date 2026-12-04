SYSTEM := $(if $(filter Windows_NT,$(OS)),Windows,$(shell uname -s))

ifeq ($(SYSTEM),Windows)
    include MakeWin.mk
else ifeq ($(SYSTEM),Darwin)
    -include MakeMac.mk
else
    -include MakeLinux.mk
endif

.PHONY: help venv test c4d-test blend-test run-houdini lint typecheck

include MakePkg.mk

help: ## Show this help message
	@awk '/^[a-zA-Z_-]+:.*?## / {printf "\033[36m%-20s\033[0m %s\n", $$1, substr($$0, index($$0, "##")+3)}' $(MAKEFILE_LIST)

venv:
	python -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install --group dev
	make pkg-install

sync-deps: pkg-install ## Install/update dev dependency group
	$(PIP) install --group dev

format:
	$(PYTHON) -m black plugins packages tests out
	$(PYTHON) -m isort plugins packages tests out

lint: ## Lint packages/ and tests/ (extra paths via ARGS)
	$(PYTHON) -m pylint --rcfile=pyproject.toml $(PKG_PATHS) tests

typecheck: ## Typecheck packages/ and tests/ (extra paths via ARGS)
	$(PYTHON) -m mypy --config-file=pyproject.toml --python-version=3.11 $(PKG_PATHS) tests

all: format lint typecheck ## Lint and typecheck packages/ and tests/

run-houdini: ## Run Houdini with the user preferences of this machine
	houdini

c4d-dev:
	@set "JB_TRACE=1" && \
	"$(C4D_PATH)" g_console=true

test: c4d-test blend-test ## Run evry integration test

c4d-test:
	@cls
	@echo "Running C4D tests..."
	@set "JB_ENV=test" && \
	set "g_additionalModulePath=$(C4D_PLUGIN_PATH)" && \
	"$(C4D_PYTHON)" "$(CURDIR)/tests/integration/test_flows.py" || exit /B 0

blend-test:
	@cls
	@echo "Running Blender tests..."
	@set "JB_ENV=test" && \
	set "BLENDER_USER_SCRIPTS=$(ROOT_ADDONS_PATH)" && \
	"$(BLENDER_PATH)" --factory-startup --addons $(ADDON_NAME) --python "$(CURDIR)/tests/integration/test_flows.py" || exit /B 0
