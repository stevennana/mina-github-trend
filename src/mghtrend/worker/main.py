from __future__ import annotations

import argparse
import logging
import os
import signal
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event, Lock
from uuid import uuid4

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.application.foundation import FoundationService
from mghtrend.config import Settings, load_settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot, utc_now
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


def _load_trigger_candidates(payload: dict[str, object]) -> list[TrendingCandidate]:
    raw_candidates = payload.get("candidates")
    if raw_candidates is None:
        return []
    if not isinstance(raw_candidates, list):
        raise TypeError("candidates must be a JSON array of objects")

    candidates: list[TrendingCandidate] = []
    for index, item in enumerate(raw_candidates, start=1):
        if not isinstance(item, dict):
            raise TypeError(f"candidate #{index} must be an object")
        candidates.append(TrendingCandidate.from_dict(item))
    return candidates


def _run_discovery_selection_foundation(
    payload: dict[str, object],
    *,
    store: SqliteStore,
    discovery_service: DiscoverySelectionService,
    update_snapshot: Callable[..., RuntimeSnapshot],
) -> dict[str, object]:
    try:
        candidates = _load_trigger_candidates(payload)
    except (KeyError, TypeError, ValueError) as exc:
        return {"ok": False, "message": f"Invalid trigger candidates: {exc}"}

    if not candidates:
        update_snapshot(
            status="idle",
            current_step="bootstrap-foundation",
            current_run_id=None,
            current_repo=None,
            message=(
                "Manual trigger requires injected candidates until the live "
                "GitHub Trending fetch/parser slice lands."
            ),
        )
        return {
            "ok": False,
            "message": (
                "No discovery candidates were provided. Use the foundation "
                "candidate-input path for now."
            ),
        }

    dry_run = bool(payload.get("dry_run", False))
    run_id = f"manual-{uuid4().hex[:12]}"
    started_at = utc_now()
    update_snapshot(
        status="running",
        current_step="discovery-selection-foundation",
        current_run_id=run_id,
        current_repo=None,
        message=f"Selecting from {len(candidates)} injected discovery candidates.",
        last_error=None,
    )

    try:
        decision = discovery_service.observe_and_select(candidates, seen_at=started_at)
        selected = decision.selected
        run_status = "selected" if selected is not None else "no-candidate"
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status=run_status,
                started_at=started_at,
                ended_at=utc_now(),
                selected_repo=selected.full_name if selected is not None else None,
                selected_rank=selected.rank if selected is not None else None,
            )
        )
    except Exception as exc:  # pragma: no cover - defensive
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status="failed",
                started_at=started_at,
                ended_at=utc_now(),
                error_message=str(exc),
            )
        )
        update_snapshot(
            status="idle",
            current_step="bootstrap-foundation",
            current_run_id=None,
            current_repo=None,
            last_run_status="failed",
            last_error=str(exc),
            message="Discovery selection foundation failed.",
        )
        logging.exception("Discovery selection foundation trigger failed.")
        return {"ok": False, "message": f"Discovery selection failed: {exc}"}

    if selected is None:
        update_snapshot(
            status="idle",
            current_step="bootstrap-foundation",
            current_run_id=None,
            current_repo=None,
            last_run_status=run_status,
            last_error=None,
            message="Discovery selection foundation found no eligible candidate.",
        )
        return {
            "ok": True,
            "message": "Trigger accepted; no eligible repository was selected.",
            "decision": {
                "reason": decision.reason,
                "selected": None,
                "skipped_full_names": list(decision.skipped_full_names),
            },
        }

    update_snapshot(
        status="idle",
        current_step="bootstrap-foundation",
        current_run_id=None,
        current_repo=None,
        last_run_status=run_status,
        last_error=None,
        message=(
            "Discovery selection foundation selected "
            f"{selected.full_name} at rank {selected.rank}."
        ),
    )
    return {
        "ok": True,
        "message": (
            "Trigger accepted; selected "
            f"{selected.full_name} at rank {selected.rank}."
        ),
        "decision": {
            "reason": decision.reason,
            "selected": selected.to_dict(),
            "skipped_full_names": list(decision.skipped_full_names),
        },
    }


def _serve_daemon(settings: Settings, service: FoundationService) -> int:
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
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
            return _run_discovery_selection_foundation(
                payload,
                store=store,
                discovery_service=discovery_service,
                update_snapshot=update_snapshot,
            )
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
            logging.info(
                "Daemon control endpoint ready at %s",
                control_context.endpoint_description,
            )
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
