"""Tests for tray_sentinel.config."""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

from tray_sentinel.config import (
    AppConfig,
    GeneralConfig,
    IconConfig,
    InstanceConfig,
    PluginEntry,
    load_config,
)


def test_defaults():
    """Default config should have sane values."""
    cfg = AppConfig()
    assert cfg.general.rotation_interval == 5
    assert cfg.general.evaluation_interval == 30
    assert cfg.general.log_level == "INFO"
    assert cfg.icons.icon_size == 22
    assert cfg.instance.watchdog_timeout == 30
    assert cfg.plugins == {}


def test_load_missing_file(tmp_path: Path):
    """Missing config file returns defaults."""
    cfg = load_config(tmp_path / "nonexistent.yaml")
    assert cfg.general.rotation_interval == 5


def test_load_valid_config(tmp_path: Path):
    """Valid YAML is parsed correctly."""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(dedent("""\
        general:
          rotation_interval: 10
          log_level: DEBUG
        icons:
          icon_dir: /tmp/test-icons
          icon_size: 32
        instance:
          watchdog_timeout: 60
        plugins:
          claude_hours:
            enabled: true
          cpu_temp:
            enabled: false
            warn_threshold: 80
    """))

    cfg = load_config(config_file)
    assert cfg.general.rotation_interval == 10
    assert cfg.general.log_level == "DEBUG"
    assert cfg.icons.icon_dir == "/tmp/test-icons"
    assert cfg.icons.icon_size == 32
    assert cfg.instance.watchdog_timeout == 60
    assert cfg.plugins["claude_hours"].enabled is True
    assert cfg.plugins["cpu_temp"].enabled is False
    assert cfg.plugins["cpu_temp"].extra["warn_threshold"] == 80


def test_load_malformed_yaml(tmp_path: Path):
    """Malformed YAML falls back to defaults."""
    config_file = tmp_path / "bad.yaml"
    config_file.write_text("{{{{not yaml at all")

    cfg = load_config(config_file)
    assert cfg.general.rotation_interval == 5


def test_load_non_mapping(tmp_path: Path):
    """YAML that isn't a mapping falls back to defaults."""
    config_file = tmp_path / "list.yaml"
    config_file.write_text("- item1\n- item2\n")

    cfg = load_config(config_file)
    assert cfg.general.rotation_interval == 5


def test_plugin_entry_bool():
    """Plugin config can be just true/false."""
    config_file_content = dedent("""\
        plugins:
          test_plugin: true
          disabled_plugin: false
    """)
    import yaml
    raw = yaml.safe_load(config_file_content)
    from tray_sentinel.config import _parse_plugin_entry
    assert _parse_plugin_entry("test_plugin", raw["plugins"]["test_plugin"]).enabled is True
    assert _parse_plugin_entry("disabled_plugin", raw["plugins"]["disabled_plugin"]).enabled is False


def test_unknown_config_keys_ignored(tmp_path: Path):
    """Unknown keys in sections are silently ignored."""
    config_file = tmp_path / "extra.yaml"
    config_file.write_text(dedent("""\
        general:
          rotation_interval: 3
          nonexistent_key: 42
        icons:
          icon_dir: /tmp/icons
          future_setting: true
    """))

    cfg = load_config(config_file)
    assert cfg.general.rotation_interval == 3
    assert cfg.icons.icon_dir == "/tmp/icons"
