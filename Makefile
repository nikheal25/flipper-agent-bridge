# Shortcuts for contributors, run from a clone. Users run `uv tool install .` in the clone and then use `flipper-bridge`.
# Hardware targets (setup, install-fap) need a Flipper and write to your home directory.

.PHONY: sync test lint fmt fap icons wheel setup install-fap

sync: ## Create .venv and install the Python dependencies
	uv sync

test: ## Python tests, then the C host tests under ASan/UBSan
	uv run pytest -q && fap/tests/run.sh

lint: ## Ruff check and format check on the Python side
	uvx ruff check bridge tests && uvx ruff format --check bridge tests

fmt: ## Ruff format and autofix on the Python side
	uvx ruff format bridge tests && uvx ruff check --fix bridge tests

fap: ## Build the Flipper app (needs ufbt; writes fap/dist/agent_bridge.fap)
	cd fap && ufbt

icons: ## Regenerate fap/images/*.png from the pixel art in the script
	python3 fap/tools/make_icons.py

wheel: ## Build the Python package (the Flipper app is packed inside)
	uv build --wheel

setup: ## Install or update everything from this clone
	./flipper-bridge setup

install-fap: ## Upload the built app to the Flipper over Bluetooth
	./flipper-bridge install
