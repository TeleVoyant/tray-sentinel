.PHONY: install uninstall dev lint test clean icons run

PREFIX ?= /usr/local
ICON_DIR ?= /usr/share/icons/hicolor/22x22/apps
CONFIG_DIR = $(HOME)/.config/tray-sentinel
AUTOSTART_DIR = $(HOME)/.config/autostart
PLUGIN_DIR = $(CONFIG_DIR)/plugins
BIN_DIR = $(PREFIX)/bin

# ── Install ──────────────────────────────────────────────────────────────────
install: icons
	@echo ">>> Installing tray-sentinel..."
	pip3 install --break-system-packages --user .
	# Install default config if not present
	mkdir -p $(CONFIG_DIR) $(PLUGIN_DIR)
	@if [ ! -f $(CONFIG_DIR)/config.yaml ]; then \
		cp data/config.example.yaml $(CONFIG_DIR)/config.yaml; \
		echo ">>> Installed default config to $(CONFIG_DIR)/config.yaml"; \
	fi
	# Install bundled plugins
	cp -n plugins/*.py $(PLUGIN_DIR)/ 2>/dev/null || true
	# Install autostart entry
	mkdir -p $(AUTOSTART_DIR)
	cp data/tray-sentinel.desktop $(AUTOSTART_DIR)/
	@echo ">>> Install complete. Run 'tray-sentinel' or log out and back in."

uninstall:
	pip3 uninstall --break-system-packages -y tray-sentinel 2>/dev/null || true
	rm -f $(AUTOSTART_DIR)/tray-sentinel.desktop
	@echo ">>> Uninstalled. Config preserved at $(CONFIG_DIR)/"

# ── Icons ────────────────────────────────────────────────────────────────────
icons:
	@echo ">>> Generating default icons..."
	python3 scripts/generate_icons.py

# ── Development ──────────────────────────────────────────────────────────────
dev:
	pip3 install --break-system-packages --user -e ".[dev]"

lint:
	ruff check src/ plugins/ tests/

test:
	python3 -m pytest -v --tb=short

clean:
	rm -rf build/ dist/ *.egg-info src/*.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# ── Run (development) ───────────────────────────────────────────────────────
run:
	python3 -m tray_sentinel --debug
