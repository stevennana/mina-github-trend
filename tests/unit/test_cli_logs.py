from __future__ import annotations

import time
from pathlib import Path

from mghtrend.cli.app import _latest_log_file
from mghtrend.config import ServiceConfig, Settings


def _write_log(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_latest_log_file_prefers_newest_daemon_log_over_stale_daemon_dot_log(
    tmp_path: Path,
) -> None:
    logs_dir = tmp_path / "logs"
    stale_default_log = logs_dir / "daemon.log"
    current_daemon_log = logs_dir / "daemon-20260327-160424.log"

    _write_log(stale_default_log, "stale daemon log\n")
    time.sleep(0.01)
    _write_log(current_daemon_log, "current daemon log\n")

    settings = Settings(service=ServiceConfig(logs_dir=logs_dir))

    assert _latest_log_file(settings) == current_daemon_log


def test_latest_log_file_prefers_daemon_logs_over_other_log_types(
    tmp_path: Path,
) -> None:
    logs_dir = tmp_path / "logs"
    daemon_log = logs_dir / "daemon-20260327-160424.log"
    worker_log = logs_dir / "worker-20260327-170000.log"

    _write_log(daemon_log, "daemon log\n")
    time.sleep(0.01)
    _write_log(worker_log, "worker log\n")

    settings = Settings(service=ServiceConfig(logs_dir=logs_dir))

    assert _latest_log_file(settings) == daemon_log
