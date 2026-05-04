# Contributing to tray-sentinel

Thank you for your interest in contributing! This document covers everything you need to get started.

## Development setup

```bash
# Clone
git clone https://github.com/tray-sentinel/tray-sentinel.git
cd tray-sentinel

# Install system dependencies (Debian/Parrot/Ubuntu)
sudo apt install python3 python3-gi python3-cairo python3-yaml \
    gir1.2-ayatanaappindicator3-0.1 gir1.2-notify-0.7 gir1.2-gtk-3.0

# Install in development mode
make dev

# Run in debug mode
make run
```

## Code style

We use [ruff](https://docs.astral.sh/ruff/) for linting — fast, zero-config, single tool:

```bash
make lint
```

Key rules:
- Line length: 100 characters
- Python 3.9+ syntax (use `from __future__ import annotations`)
- Imports sorted by isort rules (handled by ruff)
- Type hints encouraged but not required for plugin contributions

## Testing

```bash
make test
```

Tests use pytest. Aim for tests that don't require a display server (no GTK widget tests — those are tested manually).

## Contributing a plugin

Plugins are the easiest way to contribute. See [docs/PLUGIN_API.md](docs/PLUGIN_API.md) for the full API.

Quick checklist:
1. Copy `plugins/_template.py` to `plugins/your_plugin.py`
2. Implement the `Plugin` class with `name`, `evaluate()`, and optionally `setup()`/`teardown()`
3. Add a config example to `data/config.example.yaml`
4. Add tests in `tests/test_your_plugin.py`
5. Open a PR

### Plugin PR guidelines
- One plugin per PR
- Plugin name should be descriptive (`disk_usage`, `battery_level`, not `plugin1`)
- Include a docstring at the top explaining what it monitors and how to configure it
- If it needs I/O, use `ThreadedPlugin`
- `evaluate()` must return within 100ms

## Contributing to core

For changes to the core app (config, rotation, indicator, menu):

1. Open an issue first to discuss the change
2. Keep PRs focused — one logical change per PR
3. Add/update tests
4. Update docs if the change affects the user-facing API

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add battery level plugin
fix: icon not updating on MATE 1.28
docs: clarify ThreadedPlugin usage
refactor: extract icon path resolution
test: add rotation wraparound test
```

## Reporting issues

Include:
- ParrotOS / distro version
- Desktop environment (MATE, KDE, etc.)
- Output of `tray-sentinel --debug` (first 50 lines)
- Steps to reproduce

## License

By contributing, you agree that your contributions will be licensed under GPL-3.0-or-later.
