"""Base class for tray-sentinel plugins.

Every plugin must define a class named ``Plugin`` that inherits from
``BasePlugin`` and implements ``evaluate()``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class IndicatorState:
    """Return value from Plugin.evaluate().

    Attributes:
        color: Hex color string for the tray dot (e.g. "#e74c3c").
        label: Short text shown in the dropdown menu.
        tooltip: Longer text shown on hover or as sublabel.
        priority: Higher values appear first in the dropdown and get
                  more rotation time. Default 0.
        icon: Optional path to a small PNG/SVG badge icon for this plugin.
              Overlaid on the status circle in the tray. Set via config.yaml
              per plugin (icon: "/path/to/badge.png") or leave empty for
              color-only display.
    """

    color: str = "#888780"
    label: str = "Unknown"
    tooltip: str = ""
    priority: int = 0
    icon: str = ""


class BasePlugin:
    """Abstract base for all tray-sentinel plugins.

    Subclasses MUST override:
        name:        Unique string identifier.
        evaluate():  Return an IndicatorState with the current status.

    Subclasses MAY override:
        description:      Human-readable explanation.
        default_interval: Seconds between evaluate() calls (default: use global).
        setup():          Called once after __init__, before the first evaluate().
        teardown():       Called on shutdown.
    """

    name: str = "unnamed"
    description: str = ""
    default_interval: int | None = None

    def __init__(self, plugin_config: dict[str, Any] | None = None) -> None:
        """Initialise with optional per-plugin config from config.yaml."""
        self.plugin_config = plugin_config or {}

    def setup(self) -> None:
        """Called once at startup. Override for one-time initialisation."""

    def evaluate(self) -> IndicatorState:
        """Evaluate current state and return an IndicatorState.

        IMPORTANT: This method MUST return within 100 ms.  If your plugin
        needs I/O (HTTP, file reads, subprocess), do it in a background
        thread and cache the result — return the cached value here.
        See ``ThreadedPlugin`` for a helper.

        Returns:
            IndicatorState with color, label, tooltip, priority.
        """
        raise NotImplementedError("Plugins must implement evaluate()")

    def teardown(self) -> None:
        """Called on shutdown. Override for cleanup."""


class ThreadedPlugin(BasePlugin):
    """Plugin helper that runs heavy work in a background thread.

    Override ``_fetch()`` for the slow work.  ``evaluate()`` always returns
    the most recently cached state instantly, while ``_fetch()`` runs in a
    daemon thread on its own interval.

    This solves concern #4 — I/O-bound plugins cannot block the GLib loop.
    """

    _cache: IndicatorState | None = None
    _thread: Any = None
    _stop_event: Any = None

    def setup(self) -> None:
        import threading

        self._cache = IndicatorState(
            color="#888780", label=f"{self.name}: loading...", tooltip="Initialising"
        )
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name=f"plugin-{self.name}")
        self._thread.start()

    def _loop(self) -> None:
        import threading

        interval = self.default_interval or 60
        while not self._stop_event.is_set():
            try:
                result = self._fetch()
                if isinstance(result, IndicatorState):
                    self._cache = result
                else:
                    logger.warning("Plugin '%s' _fetch() did not return IndicatorState", self.name)
            except Exception:
                logger.exception("Plugin '%s' _fetch() raised an exception", self.name)
            self._stop_event.wait(timeout=interval)

    def _fetch(self) -> IndicatorState:
        """Override this. Runs in a background thread. May block."""
        raise NotImplementedError

    def evaluate(self) -> IndicatorState:
        """Return cached state instantly — never blocks."""
        if self._cache is None:
            return IndicatorState(color="#888780", label=f"{self.name}: loading...", tooltip="")
        return self._cache

    def teardown(self) -> None:
        if self._stop_event:
            self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
