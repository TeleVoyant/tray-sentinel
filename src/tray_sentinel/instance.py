"""Instance manager for tray-sentinel.

Handles:
- PID file locking to prevent multiple instances
- Watchdog heartbeat to detect stale instances
- Self-restart if a previous instance is unresponsive
"""

from __future__ import annotations

import atexit
import logging
import os
import signal
import sys
import time
from pathlib import Path

logger = logging.getLogger(__name__)


class InstanceManager:
    """Manages single-instance enforcement and watchdog heartbeats.

    Uses a PID file with a heartbeat timestamp to distinguish between
    a running instance and a stale/crashed one.

    The PID file format is two lines:
        <pid>
        <heartbeat_timestamp>
    """

    def __init__(self, pid_file: str, watchdog_timeout: int = 30) -> None:
        self._pid_path = Path(pid_file)
        self._watchdog_timeout = watchdog_timeout
        self._heartbeat_source_id: int | None = None

    def acquire(self) -> bool:
        """Try to become the sole instance.

        Returns True if we acquired the lock, False if another live
        instance is running.

        If a stale instance is detected (PID doesn't exist or heartbeat
        is expired), we take over.
        """
        if self._pid_path.exists():
            existing_pid, last_heartbeat = self._read_pid_file()

            if existing_pid is not None:
                # Check if process is alive
                if self._is_process_alive(existing_pid):
                    # Process alive — check heartbeat freshness
                    if last_heartbeat is not None:
                        age = time.time() - last_heartbeat
                        if age < self._watchdog_timeout:
                            logger.error(
                                "Another instance (PID %d) is running and responsive "
                                "(heartbeat %.0fs ago). Exiting.",
                                existing_pid,
                                age,
                            )
                            return False
                        else:
                            # Process alive but heartbeat stale — it's hung
                            logger.warning(
                                "Instance PID %d is alive but unresponsive "
                                "(heartbeat %.0fs ago, timeout %ds). Killing it.",
                                existing_pid,
                                age,
                                self._watchdog_timeout,
                            )
                            self._kill_stale(existing_pid)
                    else:
                        # No heartbeat timestamp — old format or corrupt
                        logger.warning(
                            "Instance PID %d alive but no heartbeat. Killing.",
                            existing_pid,
                        )
                        self._kill_stale(existing_pid)
                else:
                    # PID not alive — stale pid file
                    logger.info(
                        "Stale PID file (PID %d no longer running). Taking over.",
                        existing_pid,
                    )
            else:
                logger.info("Corrupt PID file. Overwriting.")

        # Write our PID file
        self._write_pid_file()

        # Register cleanup
        atexit.register(self._cleanup)

        logger.info("Instance lock acquired (PID %d)", os.getpid())
        return True

    def start_heartbeat(self, interval: int = 10) -> None:
        """Start periodic heartbeat updates using GLib timer."""
        from gi.repository import GLib

        # Initial heartbeat
        self._update_heartbeat()

        self._heartbeat_source_id = GLib.timeout_add(
            interval * 1000, self._on_heartbeat_tick
        )
        logger.debug("Heartbeat started (every %ds)", interval)

    def stop_heartbeat(self) -> None:
        """Stop heartbeat timer."""
        from gi.repository import GLib

        if self._heartbeat_source_id is not None:
            GLib.source_remove(self._heartbeat_source_id)
            self._heartbeat_source_id = None

    def _on_heartbeat_tick(self) -> bool:
        """GLib timer callback."""
        self._update_heartbeat()
        return True  # Keep timer alive

    def _update_heartbeat(self) -> None:
        """Update the heartbeat timestamp in the PID file."""
        try:
            self._pid_path.write_text(f"{os.getpid()}\n{time.time():.0f}\n")
        except OSError as exc:
            logger.warning("Failed to update heartbeat: %s", exc)

    def _write_pid_file(self) -> None:
        """Write current PID and timestamp."""
        try:
            self._pid_path.parent.mkdir(parents=True, exist_ok=True)
            self._pid_path.write_text(f"{os.getpid()}\n{time.time():.0f}\n")
        except OSError as exc:
            logger.error("Cannot write PID file %s: %s", self._pid_path, exc)

    def _read_pid_file(self) -> tuple[int | None, float | None]:
        """Read PID and heartbeat timestamp from PID file."""
        try:
            content = self._pid_path.read_text().strip().split("\n")
            pid = int(content[0]) if content else None
            timestamp = float(content[1]) if len(content) > 1 else None
            return pid, timestamp
        except (ValueError, IndexError, OSError):
            return None, None

    @staticmethod
    def _is_process_alive(pid: int) -> bool:
        """Check if a process with the given PID is running."""
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            # Process exists but we can't signal it (different user?)
            return True

    @staticmethod
    def _kill_stale(pid: int) -> None:
        """Send SIGTERM to a stale instance, then SIGKILL if needed."""
        try:
            os.kill(pid, signal.SIGTERM)
            # Wait briefly for it to die
            for _ in range(10):
                time.sleep(0.2)
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    logger.info("Stale instance PID %d terminated", pid)
                    return
            # Still alive — force kill
            logger.warning("SIGTERM failed for PID %d, sending SIGKILL", pid)
            os.kill(pid, signal.SIGKILL)
            time.sleep(0.5)
        except ProcessLookupError:
            pass  # Already gone
        except PermissionError:
            logger.error("Cannot kill PID %d (permission denied)", pid)

    def _cleanup(self) -> None:
        """Remove PID file on clean exit."""
        try:
            if self._pid_path.exists():
                # Only remove if it's our PID
                pid, _ = self._read_pid_file()
                if pid == os.getpid():
                    self._pid_path.unlink()
                    logger.debug("PID file removed")
        except OSError:
            pass
