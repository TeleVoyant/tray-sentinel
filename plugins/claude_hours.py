"""Claude peak hours indicator plugin.

Shows RED during weekday peak hours (5:00 AM – 11:00 AM Pacific Time)
when Claude usage is consumed more quickly.

Shows GREEN at all other times (weekday off-peak and all day on weekends).

Configuration (in config.yaml):
    plugins:
      claude_hours:
        enabled: true
        # Optional overrides:
        # timezone: "America/Los_Angeles"
        # peak_start: 5      # hour (24h format)
        # peak_end: 11        # hour (24h format)
        # color_peak: "#e74c3c"
        # color_offpeak: "#2ecc71"
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

# Try zoneinfo (Python 3.9+), fall back to dateutil, then UTC-only
_TZ_BACKEND = None
try:
    from zoneinfo import ZoneInfo

    _TZ_BACKEND = "zoneinfo"
except ImportError:
    try:
        from dateutil import tz as dateutil_tz

        _TZ_BACKEND = "dateutil"
    except ImportError:
        _TZ_BACKEND = None


def _get_timezone(tz_name: str) -> Any:
    """Get a timezone object, with fallback."""
    if _TZ_BACKEND == "zoneinfo":
        try:
            return ZoneInfo(tz_name)
        except (KeyError, Exception) as exc:
            logger.error(
                "Timezone '%s' not found via zoneinfo: %s. "
                "Install tzdata: sudo apt install tzdata",
                tz_name,
                exc,
            )
            return None
    elif _TZ_BACKEND == "dateutil":
        tz = dateutil_tz.gettz(tz_name)
        if tz is None:
            logger.error("Timezone '%s' not found via dateutil", tz_name)
        return tz
    else:
        logger.error(
            "No timezone library available. "
            "Install tzdata (sudo apt install tzdata) or python3-dateutil."
        )
        return None


# Import base AFTER defining helpers (avoids circular issues in edge cases)
from tray_sentinel.base_plugin import BasePlugin, IndicatorState  # noqa: E402


class Plugin(BasePlugin):
    """Claude peak-hours indicator."""

    name = "claude-hours"
    description = "Shows peak vs off-peak hours for Claude AI usage (Pacific Time)"
    default_interval = None  # Use global evaluation_interval

    def __init__(self, plugin_config: dict[str, Any] | None = None) -> None:
        super().__init__(plugin_config)

        self._tz_name = self.plugin_config.get("timezone", "America/Los_Angeles")
        self._peak_start = int(self.plugin_config.get("peak_start", 5))
        self._peak_end = int(self.plugin_config.get("peak_end", 11))
        self._color_peak = self.plugin_config.get("color_peak", "#e74c3c")
        self._color_offpeak = self.plugin_config.get("color_offpeak", "#2ecc71")

        self._tz = None
        self._tz_error = False

    def setup(self) -> None:
        """Resolve timezone at startup."""
        self._tz = _get_timezone(self._tz_name)
        if self._tz is None:
            self._tz_error = True
            logger.error("claude_hours: timezone resolution failed for '%s'", self._tz_name)

    def evaluate(self) -> IndicatorState:
        """Check current time against peak window."""
        if self._tz_error or self._tz is None:
            return IndicatorState(
                color="#ff8c00",
                label="Claude: TZ error",
                tooltip=f"Cannot resolve timezone '{self._tz_name}'. Install tzdata.",
                priority=10,
            )

        now = datetime.now(self._tz)
        is_weekday = now.weekday() < 5  # Mon=0, Fri=4
        is_peak_hour = self._peak_start <= now.hour < self._peak_end
        is_peak = is_weekday and is_peak_hour

        time_str = now.strftime("%I:%M %p %Z")

        if is_peak:
            # Calculate minutes remaining in peak
            minutes_left = (self._peak_end * 60) - (now.hour * 60 + now.minute)
            return IndicatorState(
                color=self._color_peak,
                label="Claude: PEAK",
                tooltip=f"PT: {time_str} — peak usage ({minutes_left}min left)",
                priority=10,
            )
        else:
            if is_weekday:
                if now.hour < self._peak_start:
                    minutes_until = (self._peak_start * 60) - (now.hour * 60 + now.minute)
                    tooltip = f"PT: {time_str} — off-peak (peak in {minutes_until}min)"
                else:
                    tooltip = f"PT: {time_str} — off-peak (peak ended)"
            else:
                day_name = now.strftime("%A")
                tooltip = f"PT: {time_str} — {day_name}, no peak hours"

            return IndicatorState(
                color=self._color_offpeak,
                label="Claude: off-peak",
                tooltip=tooltip,
                priority=10,
            )
