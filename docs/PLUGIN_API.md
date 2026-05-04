# Plugin API

tray-sentinel uses a simple plugin system. Each plugin is a Python file that defines a `Plugin` class inheriting from `BasePlugin`.

## Quick start

1. Copy the template:
   ```bash
   cp ~/.config/tray-sentinel/plugins/_template.py ~/.config/tray-sentinel/plugins/my_plugin.py
   ```

2. Edit `my_plugin.py` — implement `evaluate()`:
   ```python
   from tray_sentinel.base_plugin import BasePlugin, IndicatorState

   class Plugin(BasePlugin):
       name = "my-plugin"
       description = "Monitors something"

       def evaluate(self) -> IndicatorState:
           return IndicatorState(
               color="#2ecc71",        # Hex color for the tray dot
               label="Status: OK",    # Shown in the dropdown menu
               tooltip="Details",     # Sublabel in the dropdown
               priority=0,            # Higher = shown first
           )
   ```

3. Enable in `~/.config/tray-sentinel/config.yaml`:
   ```yaml
   plugins:
     my_plugin:
       enabled: true
   ```

4. Restart tray-sentinel or click **↻ Refresh now** in the dropdown.

## Plugin contract

### Required

| Member | Type | Description |
|--------|------|-------------|
| `name` | `str` | Unique identifier (lowercase, hyphens OK) |
| `evaluate()` | method | Returns `IndicatorState`. **Must complete within 100 ms.** |

### Optional

| Member | Type | Default | Description |
|--------|------|---------|-------------|
| `description` | `str` | `""` | Human-readable explanation |
| `default_interval` | `int \| None` | `None` | Override global evaluation interval (seconds) |
| `setup()` | method | no-op | Called once at startup |
| `teardown()` | method | no-op | Called on shutdown |

### IndicatorState fields

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `color` | `str` | `"#888780"` | Hex color for the tray icon circle |
| `label` | `str` | `"Unknown"` | Short text shown in the dropdown menu |
| `tooltip` | `str` | `""` | Longer text shown as sublabel |
| `priority` | `int` | `0` | Sort order: higher values appear first |

## I/O-heavy plugins

If your plugin needs to do network requests, run subprocesses, or read large files, **do not do it in `evaluate()`** — it will block the GTK main loop and freeze the tray icon.

Use `ThreadedPlugin` instead:

```python
from tray_sentinel.base_plugin import ThreadedPlugin, IndicatorState

class Plugin(ThreadedPlugin):
    name = "my-io-plugin"
    default_interval = 60  # Background thread checks every 60s

    def _fetch(self) -> IndicatorState:
        """Runs in a background thread. May block."""
        import urllib.request
        resp = urllib.request.urlopen("https://example.com/health", timeout=5)
        if resp.status == 200:
            return IndicatorState(color="#2ecc71", label="Service: UP")
        return IndicatorState(color="#e74c3c", label="Service: DOWN")
```

`ThreadedPlugin` handles:
- Running `_fetch()` in a daemon thread on `default_interval`
- Caching the latest result
- Returning the cached result instantly from `evaluate()` (never blocks)
- Clean thread shutdown on app exit

## Custom configuration

Any extra keys in the plugin's config block are passed as `self.plugin_config`:

```yaml
plugins:
  my_plugin:
    enabled: true
    threshold: 75
    api_url: "https://example.com/api"
```

```python
class Plugin(BasePlugin):
    def __init__(self, plugin_config=None):
        super().__init__(plugin_config)
        self._threshold = int(self.plugin_config.get("threshold", 50))
        self._api_url = self.plugin_config.get("api_url", "https://default.example.com")
```

## File location

Plugins are loaded from `~/.config/tray-sentinel/plugins/`. Files starting with `_` are ignored (templates, helpers).

## Testing your plugin

```bash
# Run from the project root:
python3 -c "
import sys; sys.path.insert(0, 'src'); sys.path.insert(0, 'plugins')
from my_plugin import Plugin
p = Plugin()
p.setup()
print(p.evaluate())
"
```
