"""Tests for tray_sentinel.instance."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from tray_sentinel.instance import InstanceManager


def test_acquire_fresh(tmp_path: Path):
    """First acquire on a fresh PID file should succeed."""
    pid_file = str(tmp_path / "test.pid")
    mgr = InstanceManager(pid_file, watchdog_timeout=30)
    assert mgr.acquire() is True
    assert Path(pid_file).exists()

    # PID file should contain our PID
    content = Path(pid_file).read_text().strip().split("\n")
    assert int(content[0]) == os.getpid()


def test_acquire_stale_pid(tmp_path: Path):
    """Acquire should succeed when PID file references a dead process."""
    pid_file = tmp_path / "test.pid"
    # Write a PID that definitely doesn't exist
    pid_file.write_text("99999999\n0\n")

    mgr = InstanceManager(str(pid_file), watchdog_timeout=30)
    assert mgr.acquire() is True


def test_acquire_corrupt_pid(tmp_path: Path):
    """Acquire should succeed when PID file is corrupt."""
    pid_file = tmp_path / "test.pid"
    pid_file.write_text("not_a_number\n")

    mgr = InstanceManager(str(pid_file), watchdog_timeout=30)
    assert mgr.acquire() is True


def test_cleanup_removes_pid(tmp_path: Path):
    """Cleanup should remove PID file if it's ours."""
    pid_file = tmp_path / "test.pid"
    mgr = InstanceManager(str(pid_file), watchdog_timeout=30)
    mgr.acquire()

    assert pid_file.exists()
    mgr._cleanup()
    assert not pid_file.exists()


def test_heartbeat_updates_timestamp(tmp_path: Path):
    """Heartbeat should update the timestamp in PID file."""
    pid_file = tmp_path / "test.pid"
    mgr = InstanceManager(str(pid_file), watchdog_timeout=30)
    mgr.acquire()

    # Read initial timestamp
    _, ts1 = mgr._read_pid_file()
    assert ts1 is not None

    time.sleep(0.1)
    mgr._update_heartbeat()

    _, ts2 = mgr._read_pid_file()
    assert ts2 is not None
    assert ts2 >= ts1


def test_is_process_alive():
    """Current process should be detected as alive."""
    assert InstanceManager._is_process_alive(os.getpid()) is True
    # Non-existent PID
    assert InstanceManager._is_process_alive(99999999) is False
