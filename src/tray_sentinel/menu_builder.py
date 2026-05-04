"""Menu builder for tray-sentinel.

Builds the GTK menu displayed when the user clicks the tray icon.
Shows all active indicators with their colored dot and status text.
"""

from __future__ import annotations

import logging
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

from tray_sentinel.base_plugin import IndicatorState  # noqa: E402

logger = logging.getLogger(__name__)

# Color dot size for menu items
DOT_SIZE = 12


def _create_color_pixbuf(hex_color: str, size: int = DOT_SIZE) -> GdkPixbuf.Pixbuf:
    """Create a small colored circle pixbuf for inline menu display."""
    try:
        import cairo

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        ctx = cairo.Context(surface)

        # Transparent background
        ctx.set_operator(cairo.OPERATOR_CLEAR)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)

        # Parse color
        h = hex_color.lstrip("#")
        r = int(h[0:2], 16) / 255.0
        g = int(h[2:4], 16) / 255.0
        b = int(h[4:6], 16) / 255.0

        # Draw filled circle
        cx, cy = size / 2.0, size / 2.0
        radius = (size / 2.0) - 1.0
        ctx.arc(cx, cy, radius, 0, 2 * 3.14159265)
        ctx.set_source_rgba(r, g, b, 1.0)
        ctx.fill()

        # Convert cairo surface to GdkPixbuf
        # Cairo ARGB32 is native-endian pre-multiplied ARGB
        # GdkPixbuf wants RGBA
        data = bytes(surface.get_data())
        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)

        # Manual pixel conversion: Cairo BGRA -> GdkPixbuf RGBA
        pixels = bytearray(size * size * 4)
        stride = surface.get_stride()
        for y in range(size):
            for x in range(size):
                offset = y * stride + x * 4
                # Cairo format: BGRA (on little-endian)
                cb, cg, cr, ca = data[offset], data[offset + 1], data[offset + 2], data[offset + 3]
                pix_offset = (y * size + x) * 4
                pixels[pix_offset] = cr
                pixels[pix_offset + 1] = cg
                pixels[pix_offset + 2] = cb
                pixels[pix_offset + 3] = ca

        pixbuf = GdkPixbuf.Pixbuf.new_from_data(
            bytes(pixels),
            GdkPixbuf.Colorspace.RGB,
            True,
            8,
            size,
            size,
            size * 4,
        )
        return pixbuf

    except (ImportError, Exception):
        # Fallback: solid color pixbuf (square, no circle)
        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        color = (r << 24) | (g << 16) | (b << 8) | 0xFF
        pixbuf.fill(color)
        return pixbuf


def build_menu(
    states: list[tuple[str, IndicatorState]],
    on_refresh: Callable[[], None] | None = None,
    on_quit: Callable[[], None] | None = None,
) -> Gtk.Menu:
    """Build the dropdown menu for the tray indicator.

    Args:
        states: List of (plugin_name, IndicatorState) tuples.
        on_refresh: Callback for the Refresh menu item.
        on_quit: Callback for the Quit menu item.

    Returns:
        A Gtk.Menu ready to be attached to the indicator.
    """
    menu = Gtk.Menu()

    if not states:
        no_plugins = Gtk.MenuItem(label="No indicators active")
        no_plugins.set_sensitive(False)
        menu.append(no_plugins)
    else:
        for plugin_name, state in states:
            item = _create_indicator_item(plugin_name, state)
            menu.append(item)

    # ── Separator ────────────────────────────────────────────────────
    menu.append(Gtk.SeparatorMenuItem())

    # ── Refresh ──────────────────────────────────────────────────────
    refresh_item = Gtk.MenuItem(label="↻ Refresh now")
    if on_refresh:
        refresh_item.connect("activate", lambda _: on_refresh())
    menu.append(refresh_item)

    # ── Separator ────────────────────────────────────────────────────
    menu.append(Gtk.SeparatorMenuItem())

    # ── Quit ─────────────────────────────────────────────────────────
    quit_item = Gtk.MenuItem(label="Quit tray-sentinel")
    if on_quit:
        quit_item.connect("activate", lambda _: on_quit())
    menu.append(quit_item)

    menu.show_all()
    return menu


def _create_indicator_item(
    plugin_name: str, state: IndicatorState
) -> Gtk.MenuItem:
    """Create a menu item with colored dot, label, and tooltip sublabel."""
    # Use a box layout for the menu item content
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

    # Color dot
    try:
        pixbuf = _create_color_pixbuf(state.color)
        image = Gtk.Image.new_from_pixbuf(pixbuf)
        box.pack_start(image, False, False, 0)
    except Exception:
        logger.debug("Could not create color dot for %s", plugin_name)

    # Text content: label (bold) + tooltip (secondary)
    text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

    label = Gtk.Label()
    label.set_markup(f"<b>{_escape_markup(state.label)}</b>")
    label.set_halign(Gtk.Align.START)
    text_box.pack_start(label, False, False, 0)

    if state.tooltip:
        sublabel = Gtk.Label()
        sublabel.set_markup(
            f'<span size="small" alpha="60%">{_escape_markup(state.tooltip)}</span>'
        )
        sublabel.set_halign(Gtk.Align.START)
        text_box.pack_start(sublabel, False, False, 0)

    box.pack_start(text_box, True, True, 0)

    # Wrap in a MenuItem
    item = Gtk.MenuItem()
    item.add(box)
    item.set_sensitive(False)  # Display-only, not clickable

    return item


def _escape_markup(text: str) -> str:
    """Escape text for Pango markup."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
