# tray-sentinel

Lightweight, plugin-based system tray indicator for MATE desktop on Linux.

A single tray icon rotates through multiple status indicators, giving you an at-a-glance overview. Click the icon to see all indicators in a dropdown with colored dots, labels, and details.

## Features

- **Rotating tray icon** — cycles through all active indicators automatically
- **Click-to-expand dropdown** — shows every indicator with colored status dot and detail text
- **Plugin system** — add your own indicators with a simple Python class
- **Threaded plugin support** — I/O-heavy plugins run in background threads without blocking the UI
- **Minimal resource usage** — no frameworks, no Electron, just GTK3 and Python
- **Single-instance with watchdog** — prevents duplicates, auto-recovers from hangs

## Built-in plugins

| Plugin | Description |
|--------|-------------|
| `claude_hours` | Shows red during Claude AI peak usage hours (weekdays 5–11 AM PT), green otherwise |
| `cpu_temp` | Monitors CPU temperature with green/orange/red thresholds |

## Requirements

- Linux with MATE desktop (tested on ParrotOS 7.1)
- Python 3.9+
- System packages:

```bash
sudo apt install python3 python3-gi python3-cairo python3-yaml \
    gir1.2-ayatanaappindicator3-0.1 gir1.2-notify-0.7 gir1.2-gtk-3.0
```

**Important:** Your MATE panel must have the **Indicator Applet** added. Right-click the panel → Add to Panel → Indicator Applet.

## Install

```bash
git clone https://github.com/tray-sentinel/tray-sentinel.git
cd tray-sentinel
make install
```

This will:
1. Install the Python package to `~/.local/`
2. Generate default icons
3. Copy config to `~/.config/tray-sentinel/config.yaml` (if not present)
4. Copy plugins to `~/.config/tray-sentinel/plugins/`
5. Add autostart entry for login

## Usage

```bash
# Run normally
tray-sentinel

# Debug mode (verbose logging to stderr)
tray-sentinel --debug

# Custom config file
tray-sentinel --config /path/to/config.yaml

# Version
tray-sentinel --version
```

## Configuration

Edit `~/.config/tray-sentinel/config.yaml`:

```yaml
general:
  rotation_interval: 5     # Seconds between cycling indicators
  evaluation_interval: 30  # Seconds between re-checking all plugins
  log_level: INFO

icons:
  icon_dir: "/usr/share/icons/hicolor/22x22/apps"
  icon_size: 22

instance:
  pid_file: "/tmp/tray-sentinel.pid"
  watchdog_timeout: 30

plugins:
  claude_hours:
    enabled: true
    # timezone: "America/Los_Angeles"
    # peak_start: 5
    # peak_end: 11
    # color_peak: "#e74c3c"
    # color_offpeak: "#2ecc71"

  # cpu_temp:
  #   enabled: true
  #   warn_threshold: 70
  #   critical_threshold: 85
```

### Icon directory

By default, icons are stored in `/usr/share/icons/hicolor/22x22/apps/`. If this is not writable (no root), they fall back to `~/.local/share/icons/hicolor/22x22/apps/`.

You can set any directory:

```yaml
icons:
  icon_dir: "/home/youruser/.local/share/icons/hicolor/32x32/apps"
  icon_size: 32
```

## Writing plugins

See [docs/PLUGIN_API.md](docs/PLUGIN_API.md) for the full guide. Quick version:

```python
from tray_sentinel.base_plugin import BasePlugin, IndicatorState

class Plugin(BasePlugin):
    name = "my-plugin"

    def evaluate(self) -> IndicatorState:
        return IndicatorState(
            color="#2ecc71",
            label="All good",
            tooltip="No issues detected",
            priority=0,
        )
```

Save to `~/.config/tray-sentinel/plugins/my_plugin.py`, enable in config, restart.

## Uninstall

```bash
make uninstall
# Config preserved at ~/.config/tray-sentinel/
# Remove manually: rm -rf ~/.config/tray-sentinel/
```

## Development

```bash
make dev      # Install in editable mode with dev deps
make test     # Run tests
make lint     # Run ruff linter
make run      # Run in debug mode
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
