"""Configuration loader for tray-sentinel.

Reads ~/.config/tray-sentinel/config.yaml with sane defaults for every field.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "tray-sentinel"
CONFIG_FILE = CONFIG_DIR / "config.yaml"
PLUGIN_DIR = CONFIG_DIR / "plugins"


@dataclass
class GeneralConfig:
    rotation_interval: int = 5
    evaluation_interval: int = 30
    log_level: str = "INFO"
    log_file: str = ""


@dataclass
class IconConfig:
    icon_dir: str = "/usr/share/icons/hicolor/22x22/apps"
    icon_size: int = 22
    fallback_icon: str = "tray-sentinel-888780"


@dataclass
class InstanceConfig:
    pid_file: str = "/tmp/tray-sentinel.pid"
    watchdog_timeout: int = 30
    heartbeat_interval: int = 10


@dataclass
class PluginEntry:
    enabled: bool = True
    interval: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AppConfig:
    general: GeneralConfig = field(default_factory=GeneralConfig)
    icons: IconConfig = field(default_factory=IconConfig)
    instance: InstanceConfig = field(default_factory=InstanceConfig)
    plugins: dict[str, PluginEntry] = field(default_factory=dict)


def _merge_section(dataclass_type: type, raw: dict[str, Any] | None) -> Any:
    """Create a dataclass instance from a dict, ignoring unknown keys."""
    if raw is None:
        return dataclass_type()
    known_fields = {f.name for f in dataclass_type.__dataclass_fields__.values()}
    filtered = {k: v for k, v in raw.items() if k in known_fields}
    return dataclass_type(**filtered)


def _parse_plugin_entry(name: str, raw: Any) -> PluginEntry:
    """Parse a single plugin config block."""
    if raw is None or raw is True:
        return PluginEntry(enabled=True)
    if raw is False:
        return PluginEntry(enabled=False)
    if not isinstance(raw, dict):
        logger.warning("Plugin '%s': invalid config format, skipping", name)
        return PluginEntry(enabled=False)

    enabled = raw.pop("enabled", True)
    interval = raw.pop("interval", None)
    return PluginEntry(enabled=bool(enabled), interval=interval, extra=raw)


def load_config(config_path: Path | None = None) -> AppConfig:
    """Load and validate config from YAML file.

    Falls back to defaults if file is missing or malformed.
    """
    path = config_path or CONFIG_FILE

    if not path.exists():
        logger.info("No config at %s, using defaults", path)
        return AppConfig()

    try:
        with open(path, "r") as fh:
            raw = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        logger.error("Failed to parse config %s: %s", path, exc)
        return AppConfig()

    if not isinstance(raw, dict):
        logger.warning("Config file is not a YAML mapping, using defaults")
        return AppConfig()

    general = _merge_section(GeneralConfig, raw.get("general"))
    icons = _merge_section(IconConfig, raw.get("icons"))
    instance = _merge_section(InstanceConfig, raw.get("instance"))

    plugins: dict[str, PluginEntry] = {}
    raw_plugins = raw.get("plugins")
    if isinstance(raw_plugins, dict):
        for name, plugin_raw in raw_plugins.items():
            plugins[str(name)] = _parse_plugin_entry(str(name), plugin_raw)

    return AppConfig(general=general, icons=icons, instance=instance, plugins=plugins)
