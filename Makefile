SYSTEM := $(if $(filter Windows_NT,$(OS)),Windows,$(shell uname -s))

ifeq ($(SYSTEM),Windows)
    include MakeWin.mk
else ifeq ($(SYSTEM),Darwin)
    -include MakeMac.mk
else
    -include MakeLinux.mk
endif

.PHONY: help venv test unit-test c4d-test blend-test run-houdini lint typecheck

include MakePkg.mk

help: ## Show this help message
	@awk '/^[a-zA-Z_-]+:.*?## / {printf "\033[36m%-20s\033[0m %s\n", $$1, substr($$0, index($$0, "##")+3)}' $(MAKEFILE_LIST)

venv:
	uv sync

sync: ## Install/update the workspace and the dev dependency group
	uv sync

format:
	uv run ruff format plugins packages tests out
	uv run ruff check plugins packages tests out --fix

lint: ## Lint packages/ and tests/ (extra paths via ARGS)
	uv run ruff check $(PKG_PATHS) tests

typecheck: ## Typecheck packages/ and tests/ (extra paths via ARGS)
	uv run mypy --config-file=pyproject.toml --python-version=3.11 $(PKG_PATHS) tests

unit-test: ## Run unit tests (integration tests need a host app)
	uv run pytest tests --ignore=tests/integration

all: format lint typecheck ## Lint and typecheck packages/ and tests/

run-houdini: ## Run Houdini with the user preferences of this machine
	houdini

c4d-dev:
	@set "JB_TRACE=1" && \
	"$(C4D_PATH)" g_console=true

test: unit-test c4d-test blend-test ## Run every test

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
