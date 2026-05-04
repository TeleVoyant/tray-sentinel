#!/usr/bin/env python3
"""Generate default tray-sentinel icons.

Produces colored circle PNGs for common status colors.
Run via: make icons
"""

from __future__ import annotations

import os
import sys

# Add src to path so we can import our renderer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from tray_sentinel.icon_renderer import ensure_icon

# Default icon colors
COLORS = [
    "#e74c3c",  # Red (peak / critical)
    "#2ecc71",  # Green (off-peak / OK)
    "#f39c12",  # Orange (warning)
    "#ff8c00",  # Dark orange (error)
    "#3498db",  # Blue (info)
    "#888780",  # Gray (neutral / fallback)
    "#9b59b6",  # Purple (custom)
]

# Default paths to try
ICON_DIRS = [
    "/usr/share/icons/hicolor/22x22/apps",
    os.path.expanduser("~/.local/share/icons/hicolor/22x22/apps"),
]


def main() -> None:
    icon_size = 22
    generated = 0

    # Find a writable icon directory
    icon_dir = None
    for d in ICON_DIRS:
        try:
            os.makedirs(d, exist_ok=True)
            # Test writability
            test_file = os.path.join(d, ".tray-sentinel-test")
            with open(test_file, "w") as f:
                f.write("test")
            os.unlink(test_file)
            icon_dir = d
            break
        except (OSError, PermissionError):
            continue

    if icon_dir is None:
        # Fall back to user dir
        icon_dir = os.path.expanduser("~/.local/share/icons/hicolor/22x22/apps")
        os.makedirs(icon_dir, exist_ok=True)

    print(f"Generating icons in: {icon_dir}")

    for color in COLORS:
        try:
            name = ensure_icon(color, icon_dir, icon_size)
            print(f"  {name}.png ({color})")
            generated += 1
        except Exception as exc:
            print(f"  FAILED: {color} — {exc}", file=sys.stderr)

    print(f"Generated {generated}/{len(COLORS)} icons")


if __name__ == "__main__":
    main()
