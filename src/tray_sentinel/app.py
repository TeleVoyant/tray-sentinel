"""Main application class for tray-sentinel.

Orchestrates: config loading, environment checks, plugin loading,
indicator creation, rotation, menu building, and shutdown.
"""

from __future__ import annotations

import logging
import signal
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from tray_sentinel.base_plugin import IndicatorState  # noqa: E402
from tray_sentinel.config import AppConfig  # noqa: E402
from tray_sentinel.environment import check_environment, show_desktop_notification  # noqa: E402
from tray_sentinel.icon_renderer import ensure_composite_icon, ensure_icon  # noqa: E402
from tray_sentinel.indicator import TrayIndicator  # noqa: E402
from tray_sentinel.instance import InstanceManager  # noqa: E402
from tray_sentinel.menu_builder import build_menu  # noqa: E402
from tray_sentinel.plugin_loader import load_plugins  # noqa: E402
from tray_sentinel.rotation import RotationController  # noqa: E402

logger = logging.getLogger(__name__)


class App:
    """Main tray-sentinel application."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._indicator: TrayIndicator | None = None
        self._rotation: RotationController | None = None
        self._instance: InstanceManager | None = None
        self._plugins: list = []

    def run(self) -> int:
        """Run the application. Returns exit code."""
        # ── Step 1: Environment checks ───────────────────────────────
        try:
            warnings = check_environment()
            for w in warnings:
                logger.warning("Environment: %s", w)
                show_desktop_notification("tray-sentinel warning", w)
        except RuntimeError as exc:
            logger.error("Fatal: %s", exc)
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        # ── Step 2: Instance lock ────────────────────────────────────
        self._instance = InstanceManager(
            pid_file=self.config.instance.pid_file,
            watchdog_timeout=self.config.instance.watchdog_timeout,
        )
        if not self._instance.acquire():
            print(
                "Another tray-sentinel instance is already running. Exiting.",
                file=sys.stderr,
            )
            return 1

        # ── Step 3: Generate fallback icon ───────────────────────────
        try:
            fallback_name = ensure_icon(
                "#888780",
                self.config.icons.icon_dir,
                self.config.icons.icon_size,
            )
        except Exception as exc:
            logger.warning("Could not generate fallback icon: %s", exc)
            fallback_name = "dialog-information"

        # ── Step 4: Create tray indicator ────────────────────────────
        try:
            self._indicator = TrayIndicator(
                icon_name=fallback_name,
                icon_dir=self.config.icons.icon_dir,
                icon_size=self.config.icons.icon_size,
            )
        except RuntimeError as exc:
            logger.error("Cannot create indicator: %s", exc)
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        # ── Step 5: Load plugins ─────────────────────────────────────
        self._plugins = load_plugins(self.config)
        if not self._plugins:
            logger.warning("No plugins loaded. Tray will show fallback icon.")
            self._indicator.set_tooltip("tray-sentinel: no plugins loaded")

        # ── Step 6: Set up rotation ──────────────────────────────────
        self._rotation = RotationController(
            plugins=self._plugins,
            rotation_interval=self.config.general.rotation_interval,
            evaluation_interval=self.config.general.evaluation_interval,
            on_icon_change=self._on_icon_change,
            on_states_updated=self._on_states_updated,
        )
        self._rotation.start()

        # ── Step 7: Start heartbeat ──────────────────────────────────
        self._instance.start_heartbeat(
            interval=self.config.instance.heartbeat_interval
        )

        # ── Step 8: Signal handlers ──────────────────────────────────
        # Use GLib.unix_signal_add for safe signal handling in the main loop
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._on_signal)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._on_signal)

        # ── Step 9: Run GTK main loop ────────────────────────────────
        logger.info("tray-sentinel running (PID %d)", __import__("os").getpid())
        try:
            Gtk.main()
        except KeyboardInterrupt:
            pass
        finally:
            self._shutdown()

        return 0

    def _on_icon_change(self, plugin_name: str, state: IndicatorState) -> None:
        """Called by rotation controller when the displayed indicator changes."""
        if self._indicator is None:
            return

        try:
            # Use composite icon if plugin has a badge icon configured
            if state.icon:
                icon_name = ensure_composite_icon(
                    state.color,
                    state.icon,
                    self.config.icons.icon_dir,
                    self.config.icons.icon_size,
                )
            else:
                icon_name = ensure_icon(
                    state.color,
                    self.config.icons.icon_dir,
                    self.config.icons.icon_size,
                )
            self._indicator.set_icon(icon_name)

            # Build rich tooltip: app name + active plugin list
            tooltip = self._build_tooltip(plugin_name, state)
            self._indicator.set_tooltip(tooltip)
        except Exception:
            logger.exception("Failed to update icon for color %s", state.color)

    def _build_tooltip(self, current_plugin: str, current_state: IndicatorState) -> str:
        """Build hover tooltip showing app name, current plugin, and all active plugins."""
        lines = [f"tray-sentinel — {current_state.label}"]

        if current_state.tooltip:
            lines.append(current_state.tooltip)

        # List all active plugins
        if self._rotation:
            all_states = self._rotation.get_all_states()
            if len(all_states) > 1:
                lines.append("")
                lines.append("Active indicators:")
                for name, st in all_states:
                    marker = "▶ " if name == current_plugin else "  "
                    lines.append(f"{marker}{st.label}")

        return "\n".join(lines)

    def _on_states_updated(self, states: list[IndicatorState]) -> None:
        """Called by rotation controller after re-evaluating all plugins."""
        if self._indicator is None or self._rotation is None:
            return

        # Rebuild the dropdown menu with current states
        all_states = self._rotation.get_all_states()
        menu = build_menu(
            states=all_states,
            on_refresh=self._on_refresh,
            on_quit=self._on_quit,
        )
        self._indicator.set_menu(menu)

    def _on_refresh(self) -> None:
        """Handle 'Refresh now' menu click."""
        if self._rotation:
            self._rotation.force_evaluate()

    def _on_quit(self) -> None:
        """Handle 'Quit' menu click."""
        self._shutdown()
        Gtk.main_quit()

    def _on_signal(self) -> bool:
        """Handle SIGTERM/SIGINT."""
        logger.info("Signal received, shutting down")
        self._shutdown()
        Gtk.main_quit()
        return False  # Remove signal source

    def _shutdown(self) -> None:
        """Clean shutdown of all components."""
        logger.info("Shutting down...")

        if self._rotation:
            self._rotation.stop()

        if self._instance:
            self._instance.stop_heartbeat()

        for plugin in self._plugins:
            try:
                plugin.teardown()
            except Exception:
                logger.exception("Plugin '%s' teardown failed", plugin.name)

        logger.info("Shutdown complete")
