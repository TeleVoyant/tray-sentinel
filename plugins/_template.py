"""Plugin template for tray-sentinel.

Copy this file to ~/.config/tray-sentinel/plugins/my_plugin.py
and implement the Plugin class.

Then enable it in ~/.config/tray-sentinel/config.yaml:
    plugins:
      my_plugin:
        enabled: true
        # any custom keys here are passed to plugin_config
"""

from __future__ import annotations

from typing import Any

from tray_sentinel.base_plugin import BasePlugin, IndicatorState

# For plugins that need I/O (HTTP, file reads, subprocess), use ThreadedPlugin:
# from tray_sentinel.base_plugin import ThreadedPlugin, IndicatorState


class Plugin(BasePlugin):
    """Short description of what this plugin monitors."""

    # REQUIRED: unique identifier (lowercase, hyphens OK)
    name = "my-plugin"

    # OPTIONAL: human-readable description
    description = "Monitors something useful"

    # OPTIONAL: override the global evaluation_interval (seconds)
    # Set to None to use the global interval from config.yaml
    default_interval = None

    def __init__(self, plugin_config: dict[str, Any] | None = None) -> None:
        super().__init__(plugin_config)
        # Read any custom config keys:
        # self._threshold = int(self.plugin_config.get("threshold", 50))

    def setup(self) -> None:
        """Called once at startup. Do one-time initialisation here."""

    def evaluate(self) -> IndicatorState:
        """Return the current indicator state.

        IMPORTANT: Must return within 100ms. For slow operations,
        use ThreadedPlugin instead and override _fetch().

        Returns:
            IndicatorState with:
                color:    Hex color for the tray dot (e.g. "#2ecc71")
                label:    Short text for the dropdown menu
                tooltip:  Longer text for hover / sublabel
                priority: Higher = shown first (default 0)
        """
        return IndicatorState(
            color="#2ecc71",
            label="My Plugin: OK",
            tooltip="Everything is fine",
            priority=0,
        )

    def teardown(self) -> None:
        """Called on shutdown. Clean up resources here."""


# ─── Example: ThreadedPlugin for I/O-heavy work ────────────────────────────
#
# from tray_sentinel.base_plugin import ThreadedPlugin, IndicatorState
#
# class Plugin(ThreadedPlugin):
#     name = "my-io-plugin"
#     description = "Checks something over the network"
#     default_interval = 60  # background thread interval
#
#     def _fetch(self) -> IndicatorState:
#         \"\"\"Runs in a background thread. May block.\"\"\"
#         import urllib.request
#         try:
#             resp = urllib.request.urlopen("https://example.com/health", timeout=5)
#             if resp.status == 200:
#                 return IndicatorState(color="#2ecc71", label="Service: UP")
#             else:
#                 return IndicatorState(color="#e74c3c", label="Service: DOWN")
#         except Exception:
#             return IndicatorState(color="#f39c12", label="Service: UNKNOWN")
