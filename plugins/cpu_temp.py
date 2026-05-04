"""CPU temperature indicator plugin (example).

Demonstrates a ThreadedPlugin that reads system sensors in a background
thread, ensuring the GLib main loop is never blocked.

Configuration (in config.yaml):
    plugins:
      cpu_temp:
        enabled: true
        warn_threshold: 70
        critical_threshold: 85
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from tray_sentinel.base_plugin import IndicatorState, ThreadedPlugin

logger = logging.getLogger(__name__)

# Thermal zone files (Linux sysfs)
THERMAL_ZONES = [
    Path("/sys/class/thermal/thermal_zone0/temp"),
    Path("/sys/class/thermal/thermal_zone1/temp"),
]


class Plugin(ThreadedPlugin):
    """CPU temperature monitor — example of a ThreadedPlugin."""

    name = "cpu-temp"
    description = "Monitors CPU temperature via Linux thermal zones"
    default_interval = 15  # Check every 15 seconds in background thread

    def __init__(self, plugin_config: dict[str, Any] | None = None) -> None:
        super().__init__(plugin_config)
        self._warn = int(self.plugin_config.get("warn_threshold", 70))
        self._critical = int(self.plugin_config.get("critical_threshold", 85))

    def _fetch(self) -> IndicatorState:
        """Read CPU temperature (runs in background thread)."""
        temp = self._read_temp()

        if temp is None:
            return IndicatorState(
                color="#888780",
                label="CPU: N/A",
                tooltip="No thermal zone found",
                priority=0,
            )

        if temp >= self._critical:
            color = "#e74c3c"
            label = f"CPU: {temp}°C CRITICAL"
        elif temp >= self._warn:
            color = "#f39c12"
            label = f"CPU: {temp}°C warm"
        else:
            color = "#2ecc71"
            label = f"CPU: {temp}°C"

        return IndicatorState(
            color=color,
            label=label,
            tooltip=f"CPU temperature: {temp}°C (warn: {self._warn}°C, critical: {self._critical}°C)",
            priority=5,
        )

    @staticmethod
    def _read_temp() -> int | None:
        """Read temperature from sysfs thermal zone."""
        for zone in THERMAL_ZONES:
            try:
                if zone.exists():
                    raw = zone.read_text().strip()
                    # Value is in millidegrees Celsius
                    return int(raw) // 1000
            except (OSError, ValueError):
                continue
        return None
