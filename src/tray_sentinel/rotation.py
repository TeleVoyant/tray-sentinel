"""Rotation controller for tray-sentinel.

Manages the cycling of indicator states in the system tray.
Each tick advances to the next plugin's indicator, updating the tray icon.
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from tray_sentinel.base_plugin import BasePlugin, IndicatorState

logger = logging.getLogger(__name__)


class RotationController:
    """Cycles through active plugin indicators.

    Maintains a sorted list of current IndicatorStates and advances
    through them on a configurable interval.

    Attributes:
        states: Current indicator states from all plugins, sorted by
                priority (descending) then name.
        current_index: Index of the currently displayed indicator.
    """

    def __init__(
        self,
        plugins: list[BasePlugin],
        rotation_interval: int = 5,
        evaluation_interval: int = 30,
        on_icon_change: Callable[[str, IndicatorState], None] | None = None,
        on_states_updated: Callable[[list[IndicatorState]], None] | None = None,
    ) -> None:
        self._plugins = plugins
        self._rotation_interval = max(1, rotation_interval)
        self._evaluation_interval = max(5, evaluation_interval)
        self._on_icon_change = on_icon_change
        self._on_states_updated = on_states_updated

        self.states: list[tuple[str, IndicatorState]] = []
        self.current_index: int = 0

        self._rotation_source_id: int | None = None
        self._evaluation_source_id: int | None = None
        self._last_evaluation: float = 0.0

    def start(self) -> None:
        """Begin rotation and evaluation timers using GLib."""
        from gi.repository import GLib

        # Initial evaluation
        self._evaluate_all()

        # Set up recurring timers
        self._rotation_source_id = GLib.timeout_add(
            self._rotation_interval * 1000, self._on_rotation_tick
        )
        self._evaluation_source_id = GLib.timeout_add(
            self._evaluation_interval * 1000, self._on_evaluation_tick
        )

        logger.info(
            "Rotation started: rotate every %ds, evaluate every %ds",
            self._rotation_interval,
            self._evaluation_interval,
        )

    def stop(self) -> None:
        """Stop all timers."""
        from gi.repository import GLib

        if self._rotation_source_id is not None:
            GLib.source_remove(self._rotation_source_id)
            self._rotation_source_id = None
        if self._evaluation_source_id is not None:
            GLib.source_remove(self._evaluation_source_id)
            self._evaluation_source_id = None

    def _evaluate_all(self) -> None:
        """Evaluate all plugins and update states list.

        Each evaluate() is wrapped in a try/except with a timeout-like
        guard: if a plugin takes too long, we skip it.
        """
        new_states: list[tuple[str, IndicatorState]] = []

        for plugin in self._plugins:
            try:
                start = time.monotonic()
                state = plugin.evaluate()
                elapsed = time.monotonic() - start

                if elapsed > 0.5:
                    logger.warning(
                        "Plugin '%s' evaluate() took %.2fs (should be <0.1s)",
                        plugin.name,
                        elapsed,
                    )

                if isinstance(state, IndicatorState):
                    # Inject badge icon from config if plugin doesn't set one
                    if not state.icon and hasattr(plugin, "_badge_icon"):
                        state.icon = plugin._badge_icon
                    new_states.append((plugin.name, state))
                else:
                    logger.warning(
                        "Plugin '%s' returned %s instead of IndicatorState",
                        plugin.name,
                        type(state).__name__,
                    )
            except Exception:
                logger.exception("Plugin '%s' evaluate() failed", plugin.name)
                # Show error state for this plugin
                new_states.append(
                    (
                        plugin.name,
                        IndicatorState(
                            color="#e74c3c",
                            label=f"{plugin.name}: ERROR",
                            tooltip="Plugin evaluation failed",
                            priority=-1,
                        ),
                    )
                )

        # Sort by priority (desc), then name (asc)
        new_states.sort(key=lambda x: (-x[1].priority, x[0]))
        self.states = new_states
        self._last_evaluation = time.monotonic()

        # Clamp index
        if self.states:
            self.current_index = self.current_index % len(self.states)
        else:
            self.current_index = 0

        # Notify
        if self._on_states_updated:
            self._on_states_updated([s for _, s in self.states])

        # Update icon to current
        self._emit_current()

    def _on_rotation_tick(self) -> bool:
        """GLib timer callback: advance to next indicator."""
        if not self.states:
            return True  # Keep timer alive

        self.current_index = (self.current_index + 1) % len(self.states)
        self._emit_current()
        return True  # Keep timer alive

    def _on_evaluation_tick(self) -> bool:
        """GLib timer callback: re-evaluate all plugins."""
        self._evaluate_all()
        return True  # Keep timer alive

    def _emit_current(self) -> None:
        """Notify listener of current indicator state."""
        if not self.states:
            return
        plugin_name, state = self.states[self.current_index]
        if self._on_icon_change:
            self._on_icon_change(plugin_name, state)

    def force_evaluate(self) -> None:
        """Force an immediate re-evaluation of all plugins."""
        self._evaluate_all()

    def get_all_states(self) -> list[tuple[str, IndicatorState]]:
        """Return all current (name, state) pairs."""
        return list(self.states)
