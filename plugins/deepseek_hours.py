"""DeepSeek peak hours indicator plugin.

Monitors DeepSeek API/chat congestion based on Beijing Time (UTC+8) patterns.

Three tiers:
  Tier 1 (RED)    — 8:00 PM – 11:00 PM BJT — China evening rush, MOST PEAK
  Tier 2 (ORANGE) — 11:00 PM – 2:00 AM BJT — Late night / maintenance window
  Tier 3 (YELLOW) — 9:00 AM – 11:00 AM BJT — Mild morning business hours rush
  OFF-PEAK (GREEN) — all other times

Configuration (in config.yaml):
    plugins:
      deepseek_hours:
        enabled: true
        # icon: "~/.config/tray-sentinel/plugins/deepseek-badge.png"
        # Override colors per tier:
        # color_tier1: "#e74c3c"
        # color_tier2: "#e67e22"
        # color_tier3: "#f1c40f"
        # color_offpeak: "#2ecc71"
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Any

from tray_sentinel.base_plugin import BasePlugin, IndicatorState

logger = logging.getLogger(__name__)

# Beijing Time is UTC+8, fixed offset (no DST)
_BJT = timezone(timedelta(hours=8))


class Plugin(BasePlugin):
    """DeepSeek congestion indicator based on Beijing Time usage patterns."""

    name = "deepseek-hours"
    description = "Shows DeepSeek API congestion tiers based on Beijing Time traffic patterns"
    default_interval = None  # Use global evaluation_interval

    def __init__(self, plugin_config: dict[str, Any] | None = None) -> None:
        super().__init__(plugin_config)

        self._color_tier1 = self.plugin_config.get("color_tier1", "#e74c3c")     # Red
        self._color_tier2 = self.plugin_config.get("color_tier2", "#e67e22")     # Orange
        self._color_tier3 = self.plugin_config.get("color_tier3", "#f1c40f")     # Yellow
        self._color_offpeak = self.plugin_config.get("color_offpeak", "#2ecc71") # Green

    def evaluate(self) -> IndicatorState:
        """Determine current DeepSeek congestion tier."""
        now = datetime.now(_BJT)
        hour = now.hour
        time_str = now.strftime("%I:%M %p BJT")

        # Tier 1: 20:00 – 22:59 BJT (8 PM – 11 PM)
        if 20 <= hour < 23:
            minutes_left = (23 * 60) - (hour * 60 + now.minute)
            return IndicatorState(
                color=self._color_tier1,
                label="DeepSeek: PEAK",
                tooltip=(
                    f"BJT: {time_str} — Tier 1: China evening rush ({minutes_left}min left)\n"
                    "R1/expert modes will queue significantly"
                ),
                priority=9,
            )

        # Tier 2: 23:00 – 01:59 BJT (11 PM – 2 AM, crosses midnight)
        if hour >= 23 or hour < 2:
            if hour >= 23:
                minutes_left = ((24 - hour + 2) * 60) - now.minute
            else:
                minutes_left = (2 * 60) - (hour * 60 + now.minute)
            return IndicatorState(
                color=self._color_tier2,
                label="DeepSeek: MAINT",
                tooltip=(
                    f"BJT: {time_str} — Tier 2: Late night / maintenance ({minutes_left}min left)\n"
                    "Expert mode may be unavailable"
                ),
                priority=9,
            )

        # Tier 3: 09:00 – 10:59 BJT (9 AM – 11 AM)
        if 9 <= hour < 11:
            minutes_left = (11 * 60) - (hour * 60 + now.minute)
            return IndicatorState(
                color=self._color_tier3,
                label="DeepSeek: BUSY",
                tooltip=(
                    f"BJT: {time_str} — Tier 3: Morning business rush ({minutes_left}min left)\n"
                    "Some slowness expected"
                ),
                priority=9,
            )

        # Off-peak
        # Find next peak window
        if hour < 9:
            next_peak = "Tier 3 (morning rush) in"
            minutes_until = (9 * 60) - (hour * 60 + now.minute)
        elif hour < 20:
            next_peak = "Tier 1 (evening rush) in"
            minutes_until = (20 * 60) - (hour * 60 + now.minute)
        else:
            # Between 11 AM and 8 PM — next is Tier 1
            next_peak = "Tier 1 (evening rush) in"
            minutes_until = (20 * 60) - (hour * 60 + now.minute)

        if minutes_until >= 60:
            until_str = f"{minutes_until // 60}h {minutes_until % 60}m"
        else:
            until_str = f"{minutes_until}min"

        return IndicatorState(
            color=self._color_offpeak,
            label="DeepSeek: clear",
            tooltip=f"BJT: {time_str} — off-peak ({next_peak} {until_str})",
            priority=9,
        )
