"""Tests for the claude_hours plugin."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest


# We need to import the plugin from the plugins/ directory
@pytest.fixture(autouse=True)
def _add_plugin_path():
    """Add project root plugins/ to sys.path for imports."""
    plugin_dir = Path(__file__).parent.parent / "plugins"
    sys.path.insert(0, str(plugin_dir))
    yield
    sys.path.remove(str(plugin_dir))


def _make_plugin(**kwargs):
    """Create a claude_hours Plugin instance."""
    import claude_hours
    return claude_hours.Plugin(plugin_config=kwargs)


def _mock_now(year=2026, month=4, day=6, hour=8, minute=30, weekday=None):
    """Create a mock datetime.now() that returns a specific time in PT."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("America/Los_Angeles")
    dt = datetime(year, month, day, hour, minute, tzinfo=tz)
    return dt


class TestClaudeHoursPlugin:
    """Test Claude hours peak/off-peak detection."""

    def test_weekday_peak_red(self):
        """Weekday 8:30 AM PT should be peak (red)."""
        plugin = _make_plugin()
        plugin.setup()

        # Monday 8:30 AM PT
        mock_dt = _mock_now(2026, 4, 6, 8, 30)  # Monday
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#e74c3c"
        assert "PEAK" in state.label

    def test_weekday_offpeak_green(self):
        """Weekday 2:00 PM PT should be off-peak (green)."""
        plugin = _make_plugin()
        plugin.setup()

        # Monday 2:00 PM PT
        mock_dt = _mock_now(2026, 4, 6, 14, 0)  # Monday
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#2ecc71"
        assert "off-peak" in state.label

    def test_weekend_green(self):
        """Weekend should always be off-peak (green)."""
        plugin = _make_plugin()
        plugin.setup()

        # Saturday 9:00 AM PT (would be peak on weekday)
        mock_dt = _mock_now(2026, 4, 4, 9, 0)  # Saturday
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#2ecc71"
        assert "off-peak" in state.label

    def test_peak_boundary_start(self):
        """Exactly 5:00 AM PT on weekday should be peak."""
        plugin = _make_plugin()
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 5, 0)  # Monday 5:00 AM
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#e74c3c"

    def test_peak_boundary_end(self):
        """Exactly 11:00 AM PT on weekday should be off-peak."""
        plugin = _make_plugin()
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 11, 0)  # Monday 11:00 AM
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#2ecc71"

    def test_before_peak(self):
        """4:59 AM PT on weekday should be off-peak."""
        plugin = _make_plugin()
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 4, 59)
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#2ecc71"

    def test_custom_colors(self):
        """Custom colors from config should be used."""
        plugin = _make_plugin(color_peak="#ff0000", color_offpeak="#00ff00")
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 8, 0)
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#ff0000"

    def test_custom_peak_window(self):
        """Custom peak hours from config should be respected."""
        plugin = _make_plugin(peak_start=9, peak_end=17)
        plugin.setup()

        # 8:00 AM should be off-peak with 9-17 window
        mock_dt = _mock_now(2026, 4, 6, 8, 0)
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.color == "#2ecc71"

    def test_tooltip_has_time(self):
        """Tooltip should include the current PT time."""
        plugin = _make_plugin()
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 8, 30)
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert "PT:" in state.tooltip or "AM" in state.tooltip or "PM" in state.tooltip

    def test_priority_is_high(self):
        """Claude hours should have high priority."""
        plugin = _make_plugin()
        plugin.setup()

        mock_dt = _mock_now(2026, 4, 6, 8, 0)
        with patch("claude_hours.datetime") as mock_datetime:
            mock_datetime.now.return_value = mock_dt
            mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)
            state = plugin.evaluate()

        assert state.priority >= 5
