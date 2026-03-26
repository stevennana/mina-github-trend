from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

from croniter import croniter

from mghtrend.config import Settings, default_config_text
from mghtrend.domain.runtime import RuntimeSnapshot, utc_now
from mghtrend.infrastructure.control_socket import control_endpoint_files
from mghtrend.infrastructure.sqlite_store import SqliteStore


@dataclass(slots=True)
class ValidationResult:
    errors: list[str]
    warnings: list[str]
    checks: list[tuple[str, str]]

    @property
    def ok(self) -> bool:
        return not self.errors


class FoundationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = SqliteStore(settings.database_path)

    def ensure_runtime(self) -> None:
        self.settings.ensure_runtime_dirs()
        self.store.ensure_schema()

    def initialize_config(self, *, force: bool = False) -> Path:
        config_path = self.settings.config_path
        config_path.parent.mkdir(parents=True, exist_ok=True)
        if config_path.exists() and not force:
            raise FileExistsError(f"Config already exists at {config_path}")
        config_path.write_text(default_config_text(), encoding="utf-8")
        self.ensure_runtime()
        return config_path

    def compute_next_run_at(self) -> str:
        zone = ZoneInfo(self.settings.service.timezone)
        now = datetime.now(zone)
        next_run = cast(datetime, croniter(self.settings.schedule.cron, now).get_next(datetime))
        return next_run.isoformat()

    def seed_idle_snapshot(
        self,
        *,
        pid: int | None,
        status: str = "idle",
        message: str | None = None,
    ) -> RuntimeSnapshot:
        snapshot = RuntimeSnapshot(
            status=status,
            pid=pid,
            started_at=utc_now(),
            current_step="discovery-selection",
            next_run_at=self.compute_next_run_at(),
            socket_path=str(self.settings.socket_path),
            message=message or "Daemon is ready for GitHub Trending discovery.",
        )
        self.store.save_snapshot(snapshot)
        return snapshot

    def mark_stopped(
        self,
        *,
        last_error: str | None = None,
    ) -> RuntimeSnapshot:
        snapshot = self.store.load_snapshot()
        snapshot.status = "stopped"
        snapshot.pid = None
        snapshot.started_at = None
        snapshot.current_step = None
        snapshot.current_run_id = None
        snapshot.current_repo = None
        snapshot.next_run_at = None
        snapshot.socket_path = None
        snapshot.last_error = last_error
        snapshot.message = "Daemon is not running."
        self.store.save_snapshot(snapshot)
        return snapshot

    def reconcile_stale_runtime(
        self,
        *,
        daemon_running: bool,
        last_error: str | None = None,
    ) -> RuntimeSnapshot:
        snapshot = self.store.load_snapshot()
        if daemon_running:
            return snapshot

        self.cleanup_stale_runtime_files()
        if snapshot.status == "stopped" and last_error is None:
            return snapshot
        return self.mark_stopped(last_error=last_error or snapshot.last_error)

    def validate(self) -> ValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        checks: list[tuple[str, str]] = []

        def record(name: str, ok: bool, detail: str) -> None:
            checks.append((name, "ok" if ok else detail))

        self.ensure_runtime()

        try:
            self.compute_next_run_at()
            record("schedule", True, "valid")
        except Exception as exc:  # pragma: no cover - defensive
            errors.append(f"Invalid cron/timezone configuration: {exc}")
            record("schedule", False, "invalid")

        git_available = shutil.which("git") is not None
        if not git_available:
            errors.append("`git` is not available in PATH.")
        record("git", git_available, "missing")

        required_directories = {
            "data_dir": self.settings.service.data_dir,
            "logs_dir": self.settings.service.logs_dir,
            "runtime_dir": self.settings.service.runtime_dir,
            "artifacts_dir": self.settings.service.artifacts_dir,
            "workspace_root": self.settings.service.workspace_root,
        }
        for name, path in required_directories.items():
            try:
                path.mkdir(parents=True, exist_ok=True)
                probe = path / ".write-probe"
                probe.write_text("ok", encoding="utf-8")
                probe.unlink()
                record(name, True, str(path))
            except OSError as exc:
                errors.append(f"{name} is not writable: {exc}")
                record(name, False, "not writable")

        if not self.settings.llm.base or not self.settings.llm.token or not self.settings.llm.model:
            errors.append(
                "LLM env vars `LLM_BASE`, `TOKEN`, and `MODEL` are required "
                "for real analysis runs."
            )
            record("llm", False, "missing env")
        else:
            record("llm", True, "configured")

        if self.settings.publisher.enabled and not self.settings.publisher.dry_run:
            missing_publisher = [
                name
                for name, value in {
                    "SITE_URL": self.settings.publisher.site_url,
                    "API_KEY": self.settings.publisher.api_key,
                }.items()
                if not value
            ]
            if missing_publisher:
                errors.append(
                    "Minakeep publication is enabled but the following env vars are "
                    f"missing: {', '.join(missing_publisher)}"
                )
                record("publisher", False, "missing env")
            else:
                record("publisher", True, "configured")
        else:
            warnings.append(
                "Publisher is disabled or dry-run only; real note publication will be skipped."
            )
            record("publisher", True, "dry-run or disabled")

        return ValidationResult(errors=errors, warnings=warnings, checks=checks)

    def cleanup_stale_workspaces(self) -> list[Path]:
        self.ensure_runtime()
        removed: list[Path] = []
        cutoff = datetime.now() - timedelta(hours=self.settings.runtime.stale_workspace_hours)
        root = self.settings.service.workspace_root.resolve()
        if not root.exists():
            return removed
        for child in root.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            target = child.resolve()
            if target == root or not target.is_relative_to(root):
                continue
            modified = datetime.fromtimestamp(target.stat().st_mtime)
            if modified >= cutoff:
                continue
            shutil.rmtree(target)
            removed.append(child)
        return removed

    def repair_startup_workspaces(self) -> list[Path]:
        self.ensure_runtime()
        removed: list[Path] = []
        root = self.settings.service.workspace_root.resolve()
        if not root.exists():
            return removed
        for child in root.iterdir():
            if not child.is_dir() or child.is_symlink():
                continue
            target = child.resolve()
            if target == root or not target.is_relative_to(root):
                continue
            shutil.rmtree(target)
            removed.append(child)
        return removed

    def cleanup_stale_runtime_files(self) -> list[Path]:
        removed: list[Path] = []
        for path in (
            *control_endpoint_files(self.settings.socket_path),
            self.settings.pid_file,
            self.settings.heartbeat_file,
        ):
            if path.exists():
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
                removed.append(path)
        return removed

    def doctor_report(self) -> dict[str, Any]:
        validation = self.validate()
        snapshot = self.store.load_snapshot()
        return {
            "validation": validation,
            "snapshot": snapshot,
            "database_path": self.settings.database_path,
            "config_path": self.settings.config_path,
        }
