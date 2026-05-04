"""Plugin loader for tray-sentinel.

Discovers plugin .py files in the plugin directory, imports them, and
instantiates their Plugin class.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path
from typing import Any

from tray_sentinel.base_plugin import BasePlugin
from tray_sentinel.config import PLUGIN_DIR, AppConfig, PluginEntry

logger = logging.getLogger(__name__)


def _import_plugin_module(name: str, path: Path) -> Any:
    """Import a single plugin module from a file path."""
    module_name = f"tray_sentinel_plugin_{name}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot create module spec for {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_plugins(
    config: AppConfig,
    plugin_dir: Path | None = None,
) -> list[BasePlugin]:
    """Load all enabled plugins.

    Returns a list of instantiated plugin objects, sorted by name.
    Plugins that fail to load are logged and skipped.
    """
    search_dir = plugin_dir or PLUGIN_DIR
    loaded: list[BasePlugin] = []

    if not search_dir.is_dir():
        logger.warning("Plugin directory does not exist: %s", search_dir)
        return loaded

    # Discover .py files
    available_files: dict[str, Path] = {}
    for py_file in sorted(search_dir.glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        plugin_name = py_file.stem
        available_files[plugin_name] = py_file

    if not available_files:
        logger.info("No plugin files found in %s", search_dir)
        return loaded

    # Load each plugin that is enabled in config (or all if no config filter)
    for name, filepath in available_files.items():
        # Check config
        entry: PluginEntry | None = config.plugins.get(name)

        # If plugin is explicitly in config and disabled, skip
        if entry is not None and not entry.enabled:
            logger.debug("Plugin '%s' is disabled in config", name)
            continue

        # If plugin is NOT in config at all, skip (explicit opt-in)
        if entry is None:
            logger.debug("Plugin '%s' not listed in config, skipping", name)
            continue

        try:
            module = _import_plugin_module(name, filepath)
        except Exception:
            logger.exception("Failed to import plugin '%s' from %s", name, filepath)
            continue

        # Find the Plugin class
        plugin_cls = getattr(module, "Plugin", None)
        if plugin_cls is None:
            logger.error(
                "Plugin '%s' has no 'Plugin' class. "
                "Each plugin must define: class Plugin(BasePlugin): ...",
                name,
            )
            continue

        if not (isinstance(plugin_cls, type) and issubclass(plugin_cls, BasePlugin)):
            logger.error(
                "Plugin '%s': Plugin class does not inherit from BasePlugin",
                name,
            )
            continue

        # Instantiate
        try:
            extra_config = entry.extra if entry else {}
            instance = plugin_cls(plugin_config=extra_config)

            # Override interval from config
            if entry and entry.interval is not None:
                instance.default_interval = entry.interval

            # Store badge icon path from config (used by icon_renderer for composite icons)
            instance._badge_icon = extra_config.get("icon", "")

            instance.setup()
            loaded.append(instance)
            logger.info("Loaded plugin: %s (%s)", instance.name, filepath.name)
        except Exception:
            logger.exception("Failed to instantiate plugin '%s'", name)
            continue

    logger.info("Loaded %d plugin(s)", len(loaded))
    return loaded
