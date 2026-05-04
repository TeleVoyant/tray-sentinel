"""Entry point for tray-sentinel.

Usage:
    tray-sentinel            # Normal operation
    tray-sentinel --debug    # Debug logging to stderr
    tray-sentinel --version  # Print version and exit
    tray-sentinel --config PATH  # Use alternate config file
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from tray_sentinel import __version__
from tray_sentinel.config import load_config


def setup_logging(level: str, log_file: str = "") -> None:
    """Configure logging for the application."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    handlers: list[logging.Handler] = []

    # Always log to stderr
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    handlers.append(stderr_handler)

    # Optionally log to file
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                )
            )
            handlers.append(file_handler)
        except OSError as exc:
            print(f"WARNING: Cannot open log file {log_file}: {exc}", file=sys.stderr)

    logging.basicConfig(level=numeric_level, handlers=handlers, force=True)

    # Suppress noisy GTK/GLib warnings at INFO level
    if numeric_level > logging.DEBUG:
        logging.getLogger("gi").setLevel(logging.WARNING)


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="tray-sentinel",
        description="Lightweight, plugin-based MATE system tray indicator",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"tray-sentinel {__version__}",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to config file (default: ~/.config/tray-sentinel/config.yaml)",
    )
    return parser.parse_args()


def _suppress_glib_warnings() -> None:
    """Suppress harmless GDK-CRITICAL and GTK-Message warnings.

    The gdk_window_thaw_toplevel_updates assertion and colorreload-gtk-module
    warnings are internal to GDK/GTK and cannot be fixed in application code.
    They are cosmetic — everything functions correctly despite them.
    """
    import ctypes
    import ctypes.util

    try:
        # GLib's g_log_set_handler lets us intercept domain+level combos
        libglib = ctypes.CDLL(ctypes.util.find_library("glib-2.0"))

        # G_LOG_LEVEL_CRITICAL = 1 << 3 = 8, G_LOG_LEVEL_WARNING = 1 << 4 = 16
        G_LOG_LEVEL_CRITICAL = 8
        G_LOG_LEVEL_WARNING = 16

        # GLogFunc signature: void (*)(const char*, GLogLevelFlags, const char*, gpointer)
        LOG_FUNC = ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)

        # No-op handler — swallows the message
        @LOG_FUNC
        def _noop_handler(domain, level, message, user_data):
            pass

        # Keep reference alive so it's not garbage-collected
        _suppress_glib_warnings._handler_ref = _noop_handler  # type: ignore[attr-defined]

        # Suppress Gdk-CRITICAL and Gtk-Message
        libglib.g_log_set_handler(
            b"Gdk",
            G_LOG_LEVEL_CRITICAL | G_LOG_LEVEL_WARNING,
            _noop_handler,
            None,
        )
        libglib.g_log_set_handler(
            b"Gtk",
            G_LOG_LEVEL_CRITICAL | G_LOG_LEVEL_WARNING,
            _noop_handler,
            None,
        )
    except (OSError, AttributeError):
        pass  # Not critical — warnings will just show in stderr


def main() -> None:
    """Main entry point."""
    args = parse_args()

    # Suppress harmless GDK/GTK warnings before any GTK imports
    if not args.debug:
        _suppress_glib_warnings()

    # Load config first (need log settings)
    config = load_config(args.config)

    # Override log level if --debug
    log_level = "DEBUG" if args.debug else config.general.log_level
    setup_logging(log_level, config.general.log_file)

    logger = logging.getLogger(__name__)
    logger.info("tray-sentinel %s starting", __version__)

    # Import and run app
    from tray_sentinel.app import App

    app = App(config)
    exit_code = app.run()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
