from __future__ import annotations

import argparse
import logging
import os
import signal
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event, Lock
from typing import Protocol
from uuid import uuid4

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.application.editorial import EditorialArtifactService
from mghtrend.application.foundation import FoundationService
from mghtrend.application.publication import PublicationService
from mghtrend.application.workspace import WorkspaceInspectionService
from mghtrend.config import Settings, load_settings
from mghtrend.domain.discovery import TrendingCandidate, TrendingFetchMetadata, TrendingPage
from mghtrend.domain.editorial import EditorialRetentionResult, GeneratedEditorialNote
from mghtrend.domain.publication import PublishedMinakeepNote
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot, utc_now
from mghtrend.domain.workspace import WorkspaceInspectionResult
from mghtrend.infrastructure.control_socket import ControlSocketServer
from mghtrend.infrastructure.github_trending import (
    GitHubTrendingFetcher,
    parse_trending_repositories,
)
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
    cleaned = service.repair_startup_workspaces()
    if cleaned:
        logging.info("Removed %s leftover workspaces during startup repair.", len(cleaned))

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


def _load_trigger_candidates(payload: dict[str, object]) -> list[TrendingCandidate] | None:
    raw_candidates = payload.get("candidates")
    if raw_candidates is None:
        return None
    if not isinstance(raw_candidates, list):
        raise TypeError("candidates must be a JSON array of objects")

    candidates: list[TrendingCandidate] = []
    for index, item in enumerate(raw_candidates, start=1):
        if not isinstance(item, dict):
            raise TypeError(f"candidate #{index} must be an object")
        candidates.append(TrendingCandidate.from_dict(item))
    return candidates


class TrendingFetcher(Protocol):
    def fetch(
        self,
        *,
        url: str,
        timeout_sec: int,
    ) -> TrendingPage: ...


class TrendingParser(Protocol):
    def __call__(
        self,
        html: str,
        *,
        page_url: str,
    ) -> tuple[TrendingCandidate, ...]: ...


class WorkspaceInspector(Protocol):
    def inspect_candidate(
        self,
        candidate: TrendingCandidate,
        *,
        run_id: str,
    ) -> WorkspaceInspectionResult: ...


class EditorialRetainer(Protocol):
    def retain_artifacts(
        self,
        candidate: TrendingCandidate,
        inspection: WorkspaceInspectionResult,
        *,
        dry_run: bool,
        generated_at: str,
    ) -> EditorialRetentionResult: ...


class NotePublisher(Protocol):
    def publish_note(self, note: GeneratedEditorialNote) -> PublishedMinakeepNote: ...


def _fetch_metadata_payload(metadata: TrendingFetchMetadata | None) -> dict[str, object] | None:
    return metadata.to_dict() if metadata is not None else None


def _format_fetch_metadata(metadata: TrendingFetchMetadata) -> str:
    return (
        f"url={metadata.final_url} status={metadata.status_code} "
        f"content_type={metadata.content_type or '-'} bytes={metadata.content_length} "
        f"fetched_at={metadata.fetched_at}"
    )


def _run_discovery_selection(
    payload: dict[str, object],
    *,
    settings: Settings,
    store: SqliteStore,
    discovery_service: DiscoverySelectionService,
    update_snapshot: Callable[..., RuntimeSnapshot],
    fetcher: TrendingFetcher | None = None,
    parser: TrendingParser | None = None,
    workspace_inspector: WorkspaceInspector | None = None,
    editorial_retainer: EditorialRetainer | None = None,
    note_publisher: NotePublisher | None = None,
) -> dict[str, object]:
    try:
        injected_candidates = _load_trigger_candidates(payload)
    except (KeyError, TypeError, ValueError) as exc:
        return {"ok": False, "message": f"Invalid trigger candidates: {exc}"}

    dry_run = bool(payload.get("dry_run", False)) or settings.publisher.dry_run
    run_id = f"manual-{uuid4().hex[:12]}"
    started_at = utc_now()
    fetch_metadata: TrendingFetchMetadata | None = None
    selection_input = (
        f"{len(injected_candidates)} injected discovery candidates"
        if injected_candidates is not None
        else "GitHub Trending candidates"
    )
    update_snapshot(
        status="running",
        current_step="discovery-selection",
        current_run_id=run_id,
        current_repo=None,
        message=f"Selecting from {selection_input}.",
        last_error=None,
    )

    try:
        if injected_candidates is None:
            page = (fetcher or GitHubTrendingFetcher()).fetch(
                url=settings.github.trending_url,
                timeout_sec=settings.github.request_timeout_sec,
            )
            fetch_metadata = page.metadata
            logging.info("Fetched GitHub Trending page: %s", _format_fetch_metadata(fetch_metadata))
            candidates = (parser or parse_trending_repositories)(
                page.html,
                page_url=page.metadata.final_url,
            )
        else:
            candidates = tuple(injected_candidates)

        decision = discovery_service.observe_and_select(candidates, seen_at=started_at)
        selected = decision.selected
        run_status = "selected" if selected is not None else "no-candidate"
    except Exception as exc:  # pragma: no cover - defensive
        error_message = str(exc)
        if fetch_metadata is not None:
            error_message = f"{error_message} ({_format_fetch_metadata(fetch_metadata)})"
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status="failed",
                started_at=started_at,
                ended_at=utc_now(),
                error_message=error_message,
            )
        )
        update_snapshot(
            status="idle",
            current_step="discovery-selection",
            current_run_id=None,
            current_repo=None,
            last_run_status="failed",
            last_error=error_message,
            message="Trending discovery and selection failed.",
        )
        if fetch_metadata is None:
            logging.exception("Trending discovery and selection trigger failed.")
        else:
            logging.exception(
                "Trending discovery and selection trigger failed after fetch: %s",
                _format_fetch_metadata(fetch_metadata),
            )
        return {
            "ok": False,
            "message": f"Discovery selection failed: {error_message}",
            "fetch": _fetch_metadata_payload(fetch_metadata),
        }

    if selected is None:
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status=run_status,
                started_at=started_at,
                ended_at=utc_now(),
            )
        )
        update_snapshot(
            status="idle",
            current_step="discovery-selection",
            current_run_id=None,
            current_repo=None,
            last_run_status=run_status,
            last_error=None,
            message="Trending discovery found no eligible candidate.",
        )
        return {
            "ok": True,
            "message": "Trigger accepted; no eligible repository was selected.",
            "fetch": _fetch_metadata_payload(fetch_metadata),
            "decision": {
                "reason": decision.reason,
                "selected": None,
                "skipped_full_names": list(decision.skipped_full_names),
            },
        }

    update_snapshot(
        status="running",
        current_step="workspace-inspection",
        current_run_id=run_id,
        current_repo=selected.full_name,
        message=f"Inspecting {selected.full_name} in a run-scoped workspace.",
        last_error=None,
    )
    try:
        inspector = workspace_inspector or WorkspaceInspectionService(settings)
        inspection = inspector.inspect_candidate(selected, run_id=run_id)
    except Exception as exc:  # pragma: no cover - defensive
        error_message = str(exc)
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status="failed",
                started_at=started_at,
                ended_at=utc_now(),
                selected_repo=selected.full_name,
                selected_rank=selected.rank,
                error_message=error_message,
            )
        )
        update_snapshot(
            status="idle",
            current_step="workspace-inspection",
            current_run_id=None,
            current_repo=None,
            last_run_status="failed",
            last_error=error_message,
            message=f"Workspace inspection failed for {selected.full_name}.",
        )
        logging.exception("Workspace inspection failed for %s", selected.full_name)
        return {
            "ok": False,
            "message": f"Workspace inspection failed: {error_message}",
            "fetch": _fetch_metadata_payload(fetch_metadata),
            "decision": {
                "reason": decision.reason,
                "selected": selected.to_dict(),
                "skipped_full_names": list(decision.skipped_full_names),
            },
        }

    update_snapshot(
        status="running",
        current_step="editorial-artifacts",
        current_run_id=run_id,
        current_repo=selected.full_name,
        message=f"Retaining editorial artifacts for {selected.full_name}.",
        last_error=None,
    )
    finished_at = utc_now()
    try:
        retention = (editorial_retainer or EditorialArtifactService(settings)).retain_artifacts(
            selected,
            inspection,
            dry_run=dry_run,
            generated_at=finished_at,
        )
    except Exception as exc:  # pragma: no cover - defensive
        error_message = str(exc)
        retention_metadata_path = settings.service.artifacts_dir / run_id / "retained-artifact.json"
        if retention_metadata_path.is_file():
            error_message = (
                f"{error_message} (retained artifact metadata: {retention_metadata_path})"
            )
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status="failed",
                started_at=started_at,
                ended_at=finished_at,
                selected_repo=selected.full_name,
                selected_rank=selected.rank,
                error_message=error_message,
            )
        )
        update_snapshot(
            status="idle",
            current_step="editorial-artifacts",
            current_run_id=None,
            current_repo=None,
            last_run_status="failed",
            last_error=error_message,
            message=f"Editorial artifact retention failed for {selected.full_name}.",
        )
        logging.exception("Editorial artifact retention failed for %s", selected.full_name)
        return {
            "ok": False,
            "message": f"Editorial artifact retention failed: {error_message}",
            "fetch": _fetch_metadata_payload(fetch_metadata),
            "decision": {
                "reason": decision.reason,
                "selected": selected.to_dict(),
                "skipped_full_names": list(decision.skipped_full_names),
            },
            "inspection": inspection.to_dict(),
        }

    if dry_run or not settings.publisher.enabled:
        run_status = "artifact-retained"
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual-dry-run" if dry_run else "manual",
                status=run_status,
                started_at=started_at,
                ended_at=finished_at,
                selected_repo=selected.full_name,
                selected_rank=selected.rank,
                note_path=retention.retained_artifact.paths.note_path,
            )
        )
        update_snapshot(
            status="idle",
            current_step="editorial-artifacts",
            current_run_id=None,
            current_repo=None,
            last_run_status=run_status,
            last_error=None,
            message=f"Editorial artifacts retained for {selected.full_name}.",
        )
        return {
            "ok": True,
            "message": f"Trigger accepted; retained editorial artifacts for {selected.full_name}.",
            "fetch": _fetch_metadata_payload(fetch_metadata),
            "decision": {
                "reason": decision.reason,
                "selected": selected.to_dict(),
                "skipped_full_names": list(decision.skipped_full_names),
            },
            "inspection": inspection.to_dict(),
            "editorial": retention.to_dict(),
        }

    update_snapshot(
        status="running",
        current_step="minakeep-publication",
        current_run_id=run_id,
        current_repo=selected.full_name,
        message=f"Publishing {selected.full_name} to Minakeep.",
        last_error=None,
    )
    published_at = utc_now()
    try:
        publication = (note_publisher or PublicationService(settings)).publish_note(retention.note)
    except Exception as exc:  # pragma: no cover - defensive
        error_message = str(exc)
        store.append_run(
            RunRecord(
                run_id=run_id,
                trigger_type="manual",
                status="failed",
                started_at=started_at,
                ended_at=published_at,
                selected_repo=selected.full_name,
                selected_rank=selected.rank,
                note_path=retention.retained_artifact.paths.note_path,
                error_message=error_message,
            )
        )
        update_snapshot(
            status="idle",
            current_step="minakeep-publication",
            current_run_id=None,
            current_repo=None,
            last_run_status="failed",
            last_error=error_message,
            message=f"Minakeep publication failed for {selected.full_name}.",
        )
        logging.exception("Minakeep publication failed for %s", selected.full_name)
        return {
            "ok": False,
            "message": f"Minakeep publication failed: {error_message}",
            "fetch": _fetch_metadata_payload(fetch_metadata),
            "decision": {
                "reason": decision.reason,
                "selected": selected.to_dict(),
                "skipped_full_names": list(decision.skipped_full_names),
            },
            "inspection": inspection.to_dict(),
            "editorial": retention.to_dict(),
        }

    store.mark_repository_introduced(
        selected.full_name,
        introduced_at=published_at,
        run_id=run_id,
        note_id=publication.note_id,
        owner_url=publication.owner_url,
        public_url=publication.public_url,
    )
    run_status = "published"
    store.append_run(
        RunRecord(
            run_id=run_id,
            trigger_type="manual",
            status=run_status,
            started_at=started_at,
            ended_at=published_at,
            selected_repo=selected.full_name,
            selected_rank=selected.rank,
            note_path=retention.retained_artifact.paths.note_path,
            published_note_id=publication.note_id,
            published_owner_url=publication.owner_url,
            published_public_url=publication.public_url,
        )
    )
    update_snapshot(
        status="idle",
        current_step="minakeep-publication",
        current_run_id=None,
        current_repo=None,
        last_run_status=run_status,
        last_error=None,
        message=f"Minakeep publication completed for {selected.full_name}.",
    )
    return {
        "ok": True,
        "message": f"Trigger accepted; published Minakeep note for {selected.full_name}.",
        "fetch": _fetch_metadata_payload(fetch_metadata),
        "decision": {
            "reason": decision.reason,
            "selected": selected.to_dict(),
            "skipped_full_names": list(decision.skipped_full_names),
        },
        "inspection": inspection.to_dict(),
        "editorial": retention.to_dict(),
        "publication": publication.to_dict(),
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
    snapshot.message = "Daemon is running and ready for GitHub Trending discovery."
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
            return _run_discovery_selection(
                payload,
                settings=settings,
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
    parser = argparse.ArgumentParser(description="Run the daemon worker loop.")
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
