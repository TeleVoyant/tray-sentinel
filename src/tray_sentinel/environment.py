"""Environment checks for tray-sentinel.

Detects incompatible or minimal environments and warns the user.
"""

from __future__ import annotations

import logging
import os
import shutil
import sys

logger = logging.getLogger(__name__)


def check_environment() -> list[str]:
    """Run all environment checks. Returns a list of warning messages.

    Non-fatal warnings are logged and returned. Fatal issues raise RuntimeError.
    """
    warnings: list[str] = []

    # ── Display server ───────────────────────────────────────────────
    display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    if not display:
        raise RuntimeError(
            "No display server detected (DISPLAY/WAYLAND_DISPLAY not set).\n"
            "tray-sentinel requires a graphical desktop environment."
        )

    # ── Desktop environment ──────────────────────────────────────────
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    session = os.environ.get("DESKTOP_SESSION", "").lower()

    if not desktop and not session:
        warnings.append(
            "Could not detect desktop environment. "
            "tray-sentinel is designed for MATE but may work on other GTK-based desktops."
        )

    # ── Timezone data ────────────────────────────────────────────────
    tzdata_paths = [
        "/usr/share/zoneinfo/America/Los_Angeles",
        "/usr/share/zoneinfo/UTC",
    ]
    if not any(os.path.exists(p) for p in tzdata_paths):
        warnings.append(
            "Timezone data not found (/usr/share/zoneinfo/ missing or incomplete).\n"
            "Plugins that depend on timezone conversion (e.g. claude_hours) may fail.\n"
            "Fix: sudo apt install tzdata"
        )

    # ── Required GI libraries ────────────────────────────────────────
    gi_checks = [
        ("Gtk", "3.0", "gir1.2-gtk-3.0"),
    ]
    for ns, ver, pkg in gi_checks:
        try:
            import gi

            gi.require_version(ns, ver)
        except (ValueError, ImportError):
            raise RuntimeError(
                f"Required library {ns}-{ver} not found.\n"
                f"Install: sudo apt install {pkg}"
            )

    # AppIndicator — try both
    has_indicator = False
    try:
        import gi

        gi.require_version("AyatanaAppIndicator3", "0.1")
        has_indicator = True
    except (ValueError, ImportError):
        try:
            gi.require_version("AppIndicator3", "0.1")
            has_indicator = True
        except (ValueError, ImportError):
            pass

    if not has_indicator:
        raise RuntimeError(
            "No AppIndicator library found.\n"
            "Install: sudo apt install gir1.2-ayatanaappindicator3-0.1\n"
            "Also ensure 'Indicator Applet' is added to your MATE panel."
        )

    # ── Container / headless detection ───────────────────────────────
    if os.path.exists("/.dockerenv"):
        warnings.append(
            "Running inside a Docker container. "
            "tray-sentinel requires a real display server and may not work."
        )

    if os.environ.get("container") or os.path.exists("/run/.containerenv"):
        warnings.append(
            "Container environment detected. "
            "tray-sentinel requires a graphical desktop to function."
        )

    # Check if running in WSL without GUI
    if os.path.exists("/proc/version"):
        try:
            with open("/proc/version", "r") as f:
                version_info = f.read().lower()
            if "microsoft" in version_info or "wsl" in version_info:
                warnings.append(
                    "WSL detected. tray-sentinel requires a running X11/Wayland server.\n"
                    "Ensure WSLg is active or an X server (e.g. VcXsrv) is running."
                )
        except OSError:
            pass

    # ── SSH session without forwarding ───────────────────────────────
    if os.environ.get("SSH_CONNECTION") and not display:
        warnings.append(
            "SSH session detected without display forwarding. "
            "tray-sentinel cannot run without a display."
        )

    # ── Cairo availability ───────────────────────────────────────────
    try:
        import cairo  # noqa: F401
    except ImportError:
        warnings.append(
            "Cairo Python bindings not found. Icon rendering will use a lower-quality fallback.\n"
            "Install: sudo apt install python3-cairo"
        )

    return warnings


def show_desktop_notification(title: str, message: str) -> None:
    """Show a desktop notification if possible."""
    try:
        import gi

        gi.require_version("Notify", "0.7")
        from gi.repository import Notify

        if not Notify.is_initted():
            Notify.init("tray-sentinel")
        notification = Notify.Notification.new(title, message, "dialog-warning")
        notification.show()
    except (ValueError, ImportError, Exception):
        # Fallback to logger only
        logger.warning("%s: %s", title, message)
