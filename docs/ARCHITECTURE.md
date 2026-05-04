# Architecture

## Overview

tray-sentinel is a lightweight, plugin-based system tray indicator for MATE desktop on Linux. It displays a single tray icon that rotates through multiple indicator states, with a dropdown menu showing all indicators at once.

## Component diagram

```
┌─────────────────────────────────────────────────────────┐
│                    tray-sentinel                        │
│                                                         │
│  ┌──────────────┐    ┌──────────────┐                   │
│  │  __main__.py  │───▶│   app.py     │                   │
│  │  CLI + logging│    │  Orchestrator │                   │
│  └──────────────┘    └──────┬───────┘                   │
│                             │                            │
│         ┌───────────────────┼───────────────────┐        │
│         ▼                   ▼                   ▼        │
│  ┌─────────────┐   ┌──────────────┐   ┌──────────────┐  │
│  │ instance.py  │   │ indicator.py │   │plugin_loader │  │
│  │ PID + watchdog│   │ Tray icon   │   │   .py        │  │
│  └─────────────┘   └──────┬───────┘   └──────┬───────┘  │
│                           │                   │          │
│                    ┌──────┴───────┐    ┌──────┴───────┐  │
│                    │icon_renderer │    │  rotation.py │  │
│                    │  Cairo PNGs  │    │  Cycle timer │  │
│                    └──────────────┘    └──────┬───────┘  │
│                                              │          │
│                                       ┌──────┴───────┐  │
│                                       │menu_builder  │  │
│                                       │  GTK dropdown│  │
│                                       └──────────────┘  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │               ~/.config/tray-sentinel/           │    │
│  │  config.yaml    plugins/claude_hours.py          │    │
│  │                 plugins/cpu_temp.py               │    │
│  └─────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
```

## Data flow

1. **Startup**: `__main__.py` parses CLI args, loads config, hands off to `App`.
2. **Instance lock**: `InstanceManager` checks PID file. If a stale/hung instance exists, kills it and takes over.
3. **Plugin loading**: `plugin_loader` discovers `.py` files in `~/.config/tray-sentinel/plugins/`, imports enabled ones, calls `setup()`.
4. **Initial evaluation**: `RotationController` calls `evaluate()` on every plugin, collects `IndicatorState` results, sorts by priority.
5. **Icon rendering**: `icon_renderer` generates a colored circle PNG for each unique color, writes to the configured icon directory.
6. **Tray display**: `TrayIndicator` (wrapping AyatanaAppIndicator3) shows the highest-priority indicator's icon.
7. **Rotation loop**: Every N seconds (configurable), the controller advances to the next indicator's icon.
8. **Re-evaluation loop**: Every M seconds (configurable), all plugins are re-evaluated and states refreshed.
9. **Menu rebuild**: After each re-evaluation, the dropdown menu is rebuilt showing all indicators with colored dots.
10. **Heartbeat**: Every K seconds, the PID file timestamp is updated. If a second instance starts and finds the heartbeat stale, it kills the old instance.

## Threading model

The main thread runs the GLib/GTK event loop. All UI operations (icon changes, menu updates) happen on this thread.

For plugins that need I/O:

- `BasePlugin.evaluate()` runs **on the GLib main loop** — must return within 100ms.
- `ThreadedPlugin._fetch()` runs **in a daemon thread** — may block arbitrarily.
- The daemon thread caches results; `evaluate()` returns the cached value instantly.
- On shutdown, daemon threads are signaled via `threading.Event` and joined with a 2s timeout.

## Icon management

AppIndicator3 requires icons to be **files on disk**, identified by name (not by pixbuf). The icon search follows the freedesktop icon theme spec:

1. Configured directory (default: `/usr/share/icons/hicolor/22x22/apps/`)
2. User fallback: `~/.local/share/icons/hicolor/22x22/apps/`

Icons are named `tray-sentinel-RRGGBB.png` (e.g., `tray-sentinel-e74c3c.png`). They are generated lazily on first use and cached on disk.

If the configured directory is not writable (e.g., `/usr/share/` without root), icons are automatically placed in the user fallback directory.

## Configuration

YAML-based config at `~/.config/tray-sentinel/config.yaml`. Every field has a default; missing or malformed config falls back gracefully.

See `data/config.example.yaml` for the full schema with comments.

## Error handling philosophy

- **Plugins cannot crash the app.** Every `evaluate()`, `setup()`, and `teardown()` call is wrapped in try/except.
- **Missing dependencies degrade gracefully.** No Cairo? Fallback PNG renderer. No tzdata? Warning notification.
- **Stale instances are recovered.** The watchdog mechanism ensures the tray icon can always be restarted.
