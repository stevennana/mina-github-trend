from __future__ import annotations

import argparse
import logging
import os
import signal
import time
from pathlib import Path
from threading import Event, Lock

from mghtrend.application.foundation import FoundationService
from mghtrend.config import Settings, load_settings
from mghtrend.domain.runtime import RuntimeSnapshot
from mghtrend.infrastructure.control_socket import ControlSocketServer
from mghtrend.infrastructure.logging import configure_logging
from mghtrend.infrastructure.sqlite_store import SqliteStore


def run_worker(
    *,
    config_path: Path | None,
    serve: bool,
    once: bool,
    log_file: Path | None,
    log_level: str | None,
) -> int:
    settings = load_settings(config_path)
    settings.ensure_runtime_dirs()
    configure_logging(log_level or settings.runtime.log_level, log_file=log_file)

    service = FoundationService(settings)
    service.ensure_runtime()
    cleaned = service.cleanup_stale_workspaces()
    if cleaned:
        logging.info("Removed %s stale workspaces during startup.", len(cleaned))

    if once:
        service.seed_idle_snapshot(
            pid=os.getpid(),
            status="idle",
            message="Bootstrap smoke completed.",
        )
        service.mark_stopped()
        logging.info("Bootstrap smoke completed for %s", settings.database_path)
        return 0

    if not serve:
        logging.error("Choose either --once or --serve.")
        return 2

    return _serve_daemon(settings, service)


def _write_heartbeat(settings: Settings) -> None:
    settings.heartbeat_file.write_text(f"{time.time():.6f}\n", encoding="utf-8")


def _serve_daemon(settings: Settings, service: FoundationService) -> int:
    store = SqliteStore(settings.database_path)
    stop_event = Event()
    snapshot_lock = Lock()
    snapshot = service.seed_idle_snapshot(
        pid=os.getpid(),
        status="starting",
        message="Daemon is starting.",
    )
    snapshot.status = "idle"
    snapshot.message = (
        "Bootstrap foundation daemon is running; feature slices remain queued."
    )
    store.save_snapshot(snapshot)
    settings.pid_file.write_text(f"{os.getpid()}\n", encoding="utf-8")
    _write_heartbeat(settings)

    def update_snapshot(**changes: object) -> RuntimeSnapshot:
        nonlocal snapshot
        with snapshot_lock:
            payload = snapshot.to_dict()
            payload.update(changes)
            snapshot = RuntimeSnapshot.from_dict(payload)
            store.save_snapshot(snapshot)
            return snapshot

    def handle_signal(signum: int, _frame: object) -> None:
        logging.info("Received signal %s; shutting down.", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    def command_handler(payload: dict[str, object]) -> dict[str, object]:
        command = str(payload.get("command", "status"))
        if command == "status":
            return {"ok": True, "snapshot": snapshot.to_dict()}
        if command == "current":
            return {"ok": True, "snapshot": snapshot.to_dict()}
        if command == "stop":
            update_snapshot(
                status="stopping",
                message="Graceful stop requested over the control socket.",
            )
            stop_event.set()
            return {"ok": True, "message": "Stop requested."}
        if command == "trigger":
            update_snapshot(
                status="idle",
                message=(
                    "Manual trigger received, but the discovery/publishing "
                    "pipeline remains queued in active Ralph tasks."
                ),
            )
            return {
                "ok": False,
                "message": (
                    "Trigger plumbing exists, but repository processing is "
                    "intentionally left for queued feature tasks."
                ),
            }
        return {"ok": False, "message": f"Unsupported command: {command}"}

    try:
        control_server = ControlSocketServer(settings.socket_path, command_handler)
        control_context = control_server.__enter__()
    except OSError as exc:
        control_context = None
        update_snapshot(
            socket_path=None,
            message=(
                "Daemon is running, but the Unix-socket control plane is unavailable "
                f"in this environment: {exc}"
            ),
        )
        logging.warning("Control socket unavailable: %s", exc)

    try:
        if control_context is not None:
            logging.info("Daemon control socket ready at %s", settings.socket_path)
        while not stop_event.is_set():
            if control_context is not None:
                control_context.serve_once()
            _write_heartbeat(settings)
            time.sleep(settings.runtime.heartbeat_seconds)
    finally:
        if control_context is not None:
            control_context.__exit__(None, None, None)

    service.mark_stopped()
    service.cleanup_stale_runtime_files()
    logging.info("Daemon stopped.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the daemon foundation worker loop.")
    parser.add_argument("--config", type=Path, help="Optional TOML config path.")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Run the daemon loop and control socket.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a bootstrap smoke cycle and exit.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        help="Optional file path for operator-visible logs.",
    )
    parser.add_argument("--log-level", help="Override the configured log level.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return run_worker(
        config_path=args.config,
        serve=args.serve,
        once=args.once,
        log_file=args.log_file,
        log_level=args.log_level,
    )


if __name__ == "__main__":
    raise SystemExit(main())
