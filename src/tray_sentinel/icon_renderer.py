"""Icon renderer for tray-sentinel.

Generates colored circle PNG icons and installs them to the configured
icon directory. Uses Cairo for rendering.

Icons are named: tray-sentinel-RRGGBB.png
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# Try to import Cairo — graceful fallback if not available
try:
    import cairo

    HAS_CAIRO = True
except ImportError:
    HAS_CAIRO = False


def _hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    """Convert '#RRGGBB' or 'RRGGBB' to (r, g, b) floats 0.0-1.0."""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return r, g, b


def _color_to_icon_name(hex_color: str) -> str:
    """Convert '#e74c3c' to 'tray-sentinel-e74c3c'."""
    return f"tray-sentinel-{hex_color.lstrip('#').lower()}"


def ensure_icon(hex_color: str, icon_dir: str, icon_size: int) -> str:
    """Ensure an icon exists for the given color. Returns the icon name (no extension).

    If the icon file doesn't exist, it is generated using Cairo.
    If Cairo is unavailable, a minimal PPM-based fallback is used.

    Args:
        hex_color: Color as '#RRGGBB'.
        icon_dir: Directory to store/find icons.
        icon_size: Square icon size in pixels.

    Returns:
        Icon name string (e.g. 'tray-sentinel-e74c3c') suitable for
        AppIndicator3.set_icon_full().
    """
    icon_name = _color_to_icon_name(hex_color)
    icon_path = Path(icon_dir) / f"{icon_name}.png"

    if icon_path.exists():
        return icon_name

    # Ensure directory exists
    icon_path.parent.mkdir(parents=True, exist_ok=True)

    if HAS_CAIRO:
        _render_cairo(hex_color, icon_path, icon_size)
    else:
        _render_fallback(hex_color, icon_path, icon_size)

    return icon_name


def _render_cairo(hex_color: str, output_path: Path, size: int) -> None:
    """Render a filled circle icon using Cairo."""
    r, g, b = _hex_to_rgb(hex_color)

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)

    # Transparent background
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)

    # Draw filled circle
    cx, cy = size / 2.0, size / 2.0
    radius = (size / 2.0) - 1.5  # 1.5px margin for anti-aliasing

    # Outer ring (slightly darker)
    ctx.arc(cx, cy, radius, 0, 2 * 3.14159265)
    ctx.set_source_rgba(r * 0.7, g * 0.7, b * 0.7, 1.0)
    ctx.set_line_width(1.0)
    ctx.stroke()

    # Filled circle
    ctx.arc(cx, cy, radius - 0.5, 0, 2 * 3.14159265)
    ctx.set_source_rgba(r, g, b, 1.0)
    ctx.fill()

    # Write PNG
    try:
        surface.write_to_png(str(output_path))
        logger.debug("Generated icon: %s", output_path)
    except (OSError, PermissionError) as exc:
        # If /usr/share is not writable, fall back to user dir
        logger.warning("Cannot write to %s: %s. Trying user icon dir.", output_path, exc)
        fallback_dir = Path.home() / ".local" / "share" / "icons" / "hicolor" / f"{size}x{size}" / "apps"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback_path = fallback_dir / output_path.name
        surface.write_to_png(str(fallback_path))
        logger.info("Generated icon at fallback: %s", fallback_path)


def _render_fallback(hex_color: str, output_path: Path, size: int) -> None:
    """Render a minimal PNG without Cairo using raw bytes.

    Produces a simple PNG with a colored square (no circle anti-aliasing).
    This is a last resort if cairo is not installed.
    """
    import struct
    import zlib

    r_int, g_int, b_int = (
        int(hex_color.lstrip("#")[0:2], 16),
        int(hex_color.lstrip("#")[2:4], 16),
        int(hex_color.lstrip("#")[4:6], 16),
    )

    # Build raw RGBA pixel data
    rows = []
    cx, cy = size / 2.0, size / 2.0
    radius_sq = ((size / 2.0) - 1.5) ** 2

    for y in range(size):
        row = b"\x00"  # PNG filter: None
        for x in range(size):
            dx = x + 0.5 - cx
            dy = y + 0.5 - cy
            if dx * dx + dy * dy <= radius_sq:
                row += struct.pack("BBBB", r_int, g_int, b_int, 255)
            else:
                row += struct.pack("BBBB", 0, 0, 0, 0)
        rows.append(row)

    raw_data = b"".join(rows)

    def _make_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        crc = struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)
        return struct.pack(">I", len(data)) + chunk + crc

    # PNG signature
    sig = b"\x89PNG\r\n\x1a\n"

    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    ihdr = _make_chunk(b"IHDR", ihdr_data)

    # IDAT
    compressed = zlib.compress(raw_data, 9)
    idat = _make_chunk(b"IDAT", compressed)

    # IEND
    iend = _make_chunk(b"IEND", b"")

    try:
        with open(output_path, "wb") as f:
            f.write(sig + ihdr + idat + iend)
        logger.debug("Generated fallback PNG icon: %s", output_path)
    except (OSError, PermissionError) as exc:
        logger.warning("Cannot write fallback icon to %s: %s", output_path, exc)
        fallback_dir = Path.home() / ".local" / "share" / "icons" / "hicolor" / f"{size}x{size}" / "apps"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback_path = fallback_dir / output_path.name
        with open(fallback_path, "wb") as f:
            f.write(sig + ihdr + idat + iend)


def get_icon_theme_dirs(configured_dir: str, icon_size: int) -> str:
    """Return a colon-separated search path for icon themes.

    AppIndicator looks up icons by name, so we need the icon to be in
    a directory on the icon theme search path. This returns the directory
    containing the icon (NOT the icon file itself).
    """
    dirs = set()
    dirs.add(configured_dir)

    # User-local icon dir
    user_dir = Path.home() / ".local" / "share" / "icons" / "hicolor" / f"{icon_size}x{icon_size}" / "apps"
    if user_dir.is_dir():
        dirs.add(str(user_dir))

    return ":".join(dirs)


def ensure_composite_icon(
    hex_color: str,
    badge_path: str,
    icon_dir: str,
    icon_size: int,
) -> str:
    """Generate a composite icon: status color circle + plugin badge overlay.

    The badge icon is drawn in the foreground at ~60% of the icon size,
    positioned center, with the colored status circle visible behind it
    as a ring/background.

    Args:
        hex_color: Status color as '#RRGGBB'.
        badge_path: Absolute path to plugin badge PNG/SVG.
        icon_dir: Directory to store/find icons.
        icon_size: Square icon size in pixels.

    Returns:
        Icon name string suitable for AppIndicator.
        Falls back to plain color icon if badge cannot be loaded.
    """
    if not badge_path or not Path(badge_path).is_file():
        return ensure_icon(hex_color, icon_dir, icon_size)

    # Build a unique name from color + badge filename
    badge_stem = Path(badge_path).stem.lower().replace(" ", "-")
    color_hex = hex_color.lstrip("#").lower()
    icon_name = f"tray-sentinel-{color_hex}-{badge_stem}"
    icon_path = Path(icon_dir) / f"{icon_name}.png"

    # Composite icons are regenerated every time because the color may change
    # for the same badge. Use a cache key to avoid unnecessary re-renders.
    # We key on color+badge — if both match, skip.
    cache_key = f"{color_hex}:{badge_path}"
    if icon_path.exists():
        # Check if the cached icon matches (stored as xattr-like sidecar)
        cache_file = icon_path.with_suffix(".cache")
        try:
            if cache_file.exists() and cache_file.read_text().strip() == cache_key:
                return icon_name
        except OSError:
            pass

    if not HAS_CAIRO:
        logger.debug("Cairo unavailable, falling back to plain color icon for composite")
        return ensure_icon(hex_color, icon_dir, icon_size)

    try:
        _render_composite_cairo(hex_color, badge_path, icon_path, icon_size)
        # Write cache marker
        try:
            icon_path.with_suffix(".cache").write_text(cache_key)
        except OSError:
            pass
        return icon_name
    except Exception:
        logger.exception("Failed to render composite icon, falling back to plain")
        return ensure_icon(hex_color, icon_dir, icon_size)


def _render_composite_cairo(
    hex_color: str, badge_path: str, output_path: Path, size: int
) -> None:
    """Render composite: colored circle background + badge icon foreground."""
    import math

    r, g, b = _hex_to_rgb(hex_color)

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)

    # ── Transparent background ───────────────────────────────────────
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)

    # ── Draw status color circle (full size) ─────────────────────────
    cx, cy = size / 2.0, size / 2.0
    radius = (size / 2.0) - 1.0

    # Outer ring
    ctx.arc(cx, cy, radius, 0, 2 * math.pi)
    ctx.set_source_rgba(r * 0.7, g * 0.7, b * 0.7, 1.0)
    ctx.set_line_width(1.0)
    ctx.stroke()

    # Filled circle
    ctx.arc(cx, cy, radius - 0.5, 0, 2 * math.pi)
    ctx.set_source_rgba(r, g, b, 1.0)
    ctx.fill()

    # ── Overlay badge icon ───────────────────────────────────────────
    badge_surface = None
    badge_ext = Path(badge_path).suffix.lower()

    try:
        if badge_ext == ".svg":
            # Try rsvg for SVG
            try:
                import gi
                gi.require_version("Rsvg", "2.0")
                from gi.repository import Rsvg

                handle = Rsvg.Handle.new_from_file(badge_path)
                # Render SVG to a temporary surface at badge_size
                badge_size = int(size * 0.60)
                badge_surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, badge_size, badge_size)
                badge_ctx = cairo.Context(badge_surface)
                # Scale SVG to fit badge_size
                dim = handle.get_dimensions()
                scale = min(badge_size / dim.width, badge_size / dim.height)
                badge_ctx.scale(scale, scale)
                handle.render_cairo(badge_ctx)
            except (ValueError, ImportError, Exception):
                logger.debug("Cannot load SVG badge, skipping overlay")
        elif badge_ext in (".png", ".jpg", ".jpeg"):
            badge_surface = cairo.ImageSurface.create_from_png(badge_path)
        else:
            logger.debug("Unsupported badge format: %s", badge_ext)
    except Exception:
        logger.debug("Failed to load badge from %s", badge_path)

    if badge_surface is not None:
        badge_w = badge_surface.get_width()
        badge_h = badge_surface.get_height()

        # Target badge size: 60% of icon, centered
        badge_target = int(size * 0.60)
        scale = min(badge_target / badge_w, badge_target / badge_h)

        scaled_w = badge_w * scale
        scaled_h = badge_h * scale

        # Center the badge
        offset_x = (size - scaled_w) / 2.0
        offset_y = (size - scaled_h) / 2.0

        ctx.save()
        ctx.translate(offset_x, offset_y)
        ctx.scale(scale, scale)
        ctx.set_source_surface(badge_surface, 0, 0)
        ctx.paint()
        ctx.restore()

    # ── Write output ─────────────────────────────────────────────────
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        surface.write_to_png(str(output_path))
        logger.debug("Generated composite icon: %s", output_path)
    except (OSError, PermissionError) as exc:
        logger.warning("Cannot write to %s: %s. Trying user icon dir.", output_path, exc)
        fallback_dir = Path.home() / ".local" / "share" / "icons" / "hicolor" / f"{size}x{size}" / "apps"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback_path = fallback_dir / output_path.name
        surface.write_to_png(str(fallback_path))
