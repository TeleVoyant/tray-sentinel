"""Tests for tray_sentinel.icon_renderer."""

from __future__ import annotations

from pathlib import Path

import pytest

from tray_sentinel.icon_renderer import (
    _color_to_icon_name,
    _hex_to_rgb,
    ensure_icon,
)


def test_hex_to_rgb():
    """Hex color parsing."""
    assert _hex_to_rgb("#ff0000") == pytest.approx((1.0, 0.0, 0.0), abs=0.01)
    assert _hex_to_rgb("#00ff00") == pytest.approx((0.0, 1.0, 0.0), abs=0.01)
    assert _hex_to_rgb("#0000ff") == pytest.approx((0.0, 0.0, 1.0), abs=0.01)
    assert _hex_to_rgb("e74c3c") == pytest.approx((0.906, 0.298, 0.235), abs=0.01)


def test_hex_to_rgb_invalid():
    """Invalid hex should raise."""
    with pytest.raises(ValueError):
        _hex_to_rgb("#fff")
    with pytest.raises(ValueError):
        _hex_to_rgb("nope")


def test_color_to_icon_name():
    """Icon name generation from color."""
    assert _color_to_icon_name("#e74c3c") == "tray-sentinel-e74c3c"
    assert _color_to_icon_name("#2ECC71") == "tray-sentinel-2ecc71"
    assert _color_to_icon_name("888780") == "tray-sentinel-888780"


def test_ensure_icon_creates_file(tmp_path: Path):
    """ensure_icon should create a PNG file."""
    icon_dir = str(tmp_path)
    icon_name = ensure_icon("#e74c3c", icon_dir, 22)

    assert icon_name == "tray-sentinel-e74c3c"
    icon_path = tmp_path / "tray-sentinel-e74c3c.png"
    assert icon_path.exists()
    assert icon_path.stat().st_size > 0

    # Verify it's a valid PNG (starts with PNG signature)
    with open(icon_path, "rb") as f:
        header = f.read(8)
    assert header[:4] == b"\x89PNG"


def test_ensure_icon_idempotent(tmp_path: Path):
    """Calling ensure_icon twice should not regenerate."""
    icon_dir = str(tmp_path)
    ensure_icon("#ff0000", icon_dir, 22)

    icon_path = tmp_path / "tray-sentinel-ff0000.png"
    mtime1 = icon_path.stat().st_mtime

    # Second call should skip generation
    ensure_icon("#ff0000", icon_dir, 22)
    mtime2 = icon_path.stat().st_mtime
    assert mtime1 == mtime2


def test_ensure_icon_different_sizes(tmp_path: Path):
    """Different icon sizes should work."""
    for size in [16, 22, 24, 32, 48]:
        icon_name = ensure_icon("#2ecc71", str(tmp_path / f"s{size}"), size)
        icon_path = tmp_path / f"s{size}" / f"{icon_name}.png"
        assert icon_path.exists()
