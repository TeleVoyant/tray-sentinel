"""Tests for tray_sentinel.plugin_loader."""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

from tray_sentinel.config import AppConfig, PluginEntry
from tray_sentinel.plugin_loader import load_plugins


def _write_plugin(plugin_dir: Path, name: str, content: str) -> Path:
    """Write a plugin .py file to the given directory."""
    filepath = plugin_dir / f"{name}.py"
    filepath.write_text(dedent(content))
    return filepath


def test_load_valid_plugin(tmp_path: Path):
    """A valid plugin should be loaded and setup() called."""
    _write_plugin(tmp_path, "test_ok", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState

        class Plugin(BasePlugin):
            name = "test-ok"
            description = "A test plugin"

            def setup(self):
                self._setup_called = True

            def evaluate(self):
                return IndicatorState(color="#00ff00", label="OK")
    """)

    config = AppConfig()
    config.plugins["test_ok"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 1
    assert plugins[0].name == "test-ok"
    assert plugins[0]._setup_called is True


def test_disabled_plugin_skipped(tmp_path: Path):
    """Disabled plugins should not be loaded."""
    _write_plugin(tmp_path, "disabled_one", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState
        class Plugin(BasePlugin):
            name = "disabled"
            def evaluate(self):
                return IndicatorState()
    """)

    config = AppConfig()
    config.plugins["disabled_one"] = PluginEntry(enabled=False)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_unconfigured_plugin_skipped(tmp_path: Path):
    """Plugins not listed in config should not be loaded (explicit opt-in)."""
    _write_plugin(tmp_path, "unlisted", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState
        class Plugin(BasePlugin):
            name = "unlisted"
            def evaluate(self):
                return IndicatorState()
    """)

    config = AppConfig()
    # No entry for "unlisted" in config.plugins

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_plugin_without_class_skipped(tmp_path: Path):
    """Plugin file without a Plugin class should be skipped."""
    _write_plugin(tmp_path, "no_class", """\
        # This file has no Plugin class
        x = 42
    """)

    config = AppConfig()
    config.plugins["no_class"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_plugin_with_syntax_error_skipped(tmp_path: Path):
    """Plugin with syntax errors should be skipped, not crash."""
    filepath = tmp_path / "broken.py"
    filepath.write_text("def this is not valid python {{{{")

    config = AppConfig()
    config.plugins["broken"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_plugin_setup_failure_skipped(tmp_path: Path):
    """Plugin whose setup() raises should be skipped."""
    _write_plugin(tmp_path, "bad_setup", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState
        class Plugin(BasePlugin):
            name = "bad-setup"
            def setup(self):
                raise RuntimeError("setup failed")
            def evaluate(self):
                return IndicatorState()
    """)

    config = AppConfig()
    config.plugins["bad_setup"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_underscore_files_ignored(tmp_path: Path):
    """Files starting with _ should be ignored (templates, __init__)."""
    _write_plugin(tmp_path, "_template", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState
        class Plugin(BasePlugin):
            name = "template"
            def evaluate(self):
                return IndicatorState()
    """)

    config = AppConfig()
    config.plugins["_template"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 0


def test_config_interval_override(tmp_path: Path):
    """Per-plugin interval from config should override default_interval."""
    _write_plugin(tmp_path, "interval_test", """\
        from tray_sentinel.base_plugin import BasePlugin, IndicatorState
        class Plugin(BasePlugin):
            name = "interval-test"
            default_interval = 60
            def evaluate(self):
                return IndicatorState()
    """)

    config = AppConfig()
    config.plugins["interval_test"] = PluginEntry(enabled=True, interval=10)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 1
    assert plugins[0].default_interval == 10


def test_nonexistent_plugin_dir(tmp_path: Path):
    """Non-existent plugin directory should return empty list."""
    config = AppConfig()
    plugins = load_plugins(config, plugin_dir=tmp_path / "nope")
    assert len(plugins) == 0


def test_multiple_plugins_loaded(tmp_path: Path):
    """Multiple valid plugins should all be loaded."""
    for i in range(3):
        _write_plugin(tmp_path, f"plugin_{i}", f"""\
            from tray_sentinel.base_plugin import BasePlugin, IndicatorState
            class Plugin(BasePlugin):
                name = "plugin-{i}"
                def evaluate(self):
                    return IndicatorState(color="#{'%02x' % (i * 80)}0000", label="P{i}")
        """)

    config = AppConfig()
    for i in range(3):
        config.plugins[f"plugin_{i}"] = PluginEntry(enabled=True)

    plugins = load_plugins(config, plugin_dir=tmp_path)
    assert len(plugins) == 3
