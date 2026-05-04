"""AppIndicator wrapper for tray-sentinel.

Wraps AyatanaAppIndicator3 (or falls back to AppIndicator3) to provide
the system tray icon with dynamic icon switching and menu attachment.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")

# Try Ayatana first (Debian Trixie / Parrot 7.1), fall back to old lib
_INDICATOR_LIB = None
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as appindicator

    _INDICATOR_LIB = "AyatanaAppIndicator3"
except (ValueError, ImportError):
    try:
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3 as appindicator

        _INDICATOR_LIB = "AppIndicator3"
    except (ValueError, ImportError):
        appindicator = None  # type: ignore[assignment]

from gi.repository import Gtk  # noqa: E402

logger = logging.getLogger(__name__)

APPINDICATOR_ID = "tray-sentinel"


class TrayIndicator:
    """System tray indicator using AyatanaAppIndicator3.

    Manages the tray icon lifecycle: creation, icon updates, and
    menu attachment.
    """

    def __init__(
        self,
        icon_name: str,
        icon_dir: str,
        icon_size: int,
    ) -> None:
        if appindicator is None:
            raise RuntimeError(
                "Neither AyatanaAppIndicator3 nor AppIndicator3 is available.\n"
                "Install: sudo apt install gir1.2-ayatanaappindicator3-0.1"
            )

        logger.info("Using indicator library: %s", _INDICATOR_LIB)

        self._icon_dir = icon_dir
        self._icon_size = icon_size
        self._current_icon_name = icon_name

        # Set icon theme search path so AppIndicator can find our icons.
        # We need to point to the PARENT of the icon directory structure.
        # e.g. if icons are in /usr/share/icons/hicolor/22x22/apps/
        # the theme root is /usr/share/icons/hicolor
        self._theme_dirs = self._compute_theme_dirs()

        self._indicator = appindicator.Indicator.new(
            APPINDICATOR_ID,
            icon_name,
            appindicator.IndicatorCategory.APPLICATION_STATUS,
        )
        self._indicator.set_status(appindicator.IndicatorStatus.ACTIVE)

        # Set icon theme path
        for theme_dir in self._theme_dirs:
            self._indicator.set_icon_theme_path(theme_dir)

        # Must have a menu to display
        self._menu = Gtk.Menu()
        self._indicator.set_menu(self._menu)

    def set_icon(self, icon_name: str) -> None:
        """Update the tray icon by name.

        The icon must exist as {icon_name}.png in the configured icon directory.
        AppIndicator caches icons aggressively by name, so we use set_icon_full
        which also sets the accessible description.
        """
        if icon_name == self._current_icon_name:
            return

        self._current_icon_name = icon_name

        # AppIndicator caches by name — to force a refresh when the same
        # name maps to a different file, we need to toggle the theme path.
        # However for our use case, each color gets a unique name, so
        # simple set_icon_full suffices.
        self._indicator.set_icon_full(icon_name, "tray-sentinel status")

    def set_tooltip(self, text: str) -> None:
        """Set the tooltip / accessible description."""
        self._indicator.set_title(text)

    def set_menu(self, menu: Gtk.Menu) -> None:
        """Replace the dropdown menu."""
        self._menu = menu
        self._indicator.set_menu(menu)

    def _compute_theme_dirs(self) -> list[str]:
        """Compute icon theme directories from the configured icon_dir.

        AppIndicator's set_icon_theme_path expects a directory that contains
        a hicolor/ (or similar) icon theme structure, OR a flat directory
        containing the .png files directly.

        We support both:
        1. Standard: /usr/share/icons/hicolor/22x22/apps/ → theme root is /usr/share/icons/hicolor
        2. Flat: /some/custom/dir/ → we use it directly as the theme path
        """
        dirs: list[str] = []
        icon_path = Path(self._icon_dir)

        # Check if this looks like a standard icon theme path
        # e.g. /usr/share/icons/hicolor/22x22/apps
        parts = icon_path.parts
        try:
            hicolor_idx = parts.index("hicolor")
            # Theme root is everything up to and including "hicolor"
            theme_root = Path(*parts[: hicolor_idx + 1])
            dirs.append(str(theme_root))
        except ValueError:
            pass

        # Also add the flat directory itself
        if icon_path.is_dir():
            dirs.append(str(icon_path))

        # User-local icon theme
        user_theme = Path.home() / ".local" / "share" / "icons" / "hicolor"
        if user_theme.is_dir():
            dirs.append(str(user_theme))

        # User-local flat dir
        user_flat = (
            Path.home()
            / ".local"
            / "share"
            / "icons"
            / "hicolor"
            / f"{self._icon_size}x{self._icon_size}"
            / "apps"
        )
        if user_flat.is_dir():
            dirs.append(str(user_flat))

        return dirs
