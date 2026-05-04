"""Tests for tray_sentinel.rotation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from tray_sentinel.base_plugin import BasePlugin, IndicatorState
from tray_sentinel.rotation import RotationController


class MockPlugin(BasePlugin):
    """Simple mock plugin for testing."""

    def __init__(self, name: str, color: str, label: str, priority: int = 0):
        super().__init__()
        self.name = name
        self._color = color
        self._label = label
        self._priority = priority

    def evaluate(self) -> IndicatorState:
        return IndicatorState(
            color=self._color,
            label=self._label,
            tooltip=f"Tooltip for {self.name}",
            priority=self._priority,
        )


class FailingPlugin(BasePlugin):
    """Plugin that always raises."""

    name = "failing"

    def evaluate(self) -> IndicatorState:
        raise RuntimeError("Intentional failure")


def test_evaluate_all_collects_states():
    """Evaluation should collect states from all plugins."""
    plugins = [
        MockPlugin("a", "#ff0000", "A", priority=1),
        MockPlugin("b", "#00ff00", "B", priority=5),
    ]
    rc = RotationController(plugins, rotation_interval=5, evaluation_interval=30)
    rc._evaluate_all()

    assert len(rc.states) == 2
    # Sorted by priority desc: b (5) first, a (1) second
    assert rc.states[0][0] == "b"
    assert rc.states[1][0] == "a"


def test_evaluate_handles_failing_plugin():
    """Failing plugins should produce error states, not crash."""
    plugins = [
        MockPlugin("good", "#00ff00", "Good"),
        FailingPlugin(),
    ]
    rc = RotationController(plugins, rotation_interval=5, evaluation_interval=30)
    rc._evaluate_all()

    assert len(rc.states) == 2
    # Find the error state
    error_states = [s for _, s in rc.states if "ERROR" in s.label]
    assert len(error_states) == 1


def test_rotation_advances_index():
    """Rotation tick should advance the current index."""
    plugins = [
        MockPlugin("a", "#ff0000", "A"),
        MockPlugin("b", "#00ff00", "B"),
        MockPlugin("c", "#0000ff", "C"),
    ]
    icon_changes = []
    rc = RotationController(
        plugins,
        rotation_interval=5,
        evaluation_interval=30,
        on_icon_change=lambda name, s: icon_changes.append(s),
    )
    rc._evaluate_all()

    assert rc.current_index == 0

    # Simulate rotation ticks (calling the internal method directly)
    rc._on_rotation_tick()
    assert rc.current_index == 1

    rc._on_rotation_tick()
    assert rc.current_index == 2

    rc._on_rotation_tick()
    assert rc.current_index == 0  # Wraps around


def test_empty_plugins():
    """No plugins should not crash."""
    rc = RotationController([], rotation_interval=5, evaluation_interval=30)
    rc._evaluate_all()
    assert rc.states == []
    assert rc.current_index == 0
    # Rotation tick with no states should not crash
    rc._on_rotation_tick()


def test_on_icon_change_called():
    """Icon change callback should fire on evaluation and rotation."""
    plugins = [MockPlugin("a", "#ff0000", "A")]
    changes = []
    rc = RotationController(
        plugins,
        rotation_interval=5,
        evaluation_interval=30,
        on_icon_change=lambda name, s: changes.append(s.color),
    )
    rc._evaluate_all()
    assert len(changes) == 1
    assert changes[0] == "#ff0000"


def test_force_evaluate():
    """force_evaluate should re-run all plugins."""
    call_count = 0

    class CountingPlugin(BasePlugin):
        name = "counter"
        def evaluate(self):
            nonlocal call_count
            call_count += 1
            return IndicatorState(color="#aabbcc", label="Count")

    rc = RotationController([CountingPlugin()], rotation_interval=5, evaluation_interval=30)
    rc._evaluate_all()
    assert call_count == 1
    rc.force_evaluate()
    assert call_count == 2


def test_get_all_states():
    """get_all_states should return a copy."""
    plugins = [MockPlugin("a", "#ff0000", "A")]
    rc = RotationController(plugins, rotation_interval=5, evaluation_interval=30)
    rc._evaluate_all()

    states = rc.get_all_states()
    assert len(states) == 1
    assert states[0][0] == "a"

    # Modifying the returned list should not affect internal state
    states.clear()
    assert len(rc.states) == 1
