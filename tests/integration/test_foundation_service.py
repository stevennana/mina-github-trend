from __future__ import annotations

import os
from datetime import datetime, timedelta

import pytest

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.application.foundation import FoundationService
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot, utc_now
from mghtrend.infrastructure.sqlite_store import SqliteStore
from mghtrend.worker.main import _run_discovery_selection_foundation


@pytest.mark.integration
def test_sqlite_store_round_trips_runtime_snapshot_and_runs(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    store = SqliteStore(settings.database_path)

    snapshot = RuntimeSnapshot(
        status="idle",
        pid=1234,
        started_at=utc_now(),
        current_step="bootstrap",
    )
    run = RunRecord(
        run_id="run-1",
        trigger_type="manual",
        status="success",
        started_at=utc_now(),
    )

    store.save_snapshot(snapshot)
    store.append_run(run)

    loaded_snapshot = store.load_snapshot()
    loaded_runs = store.list_runs(limit=5)

    assert loaded_snapshot.pid == 1234
    assert loaded_snapshot.current_step == "bootstrap"
    assert len(loaded_runs) == 1
    assert loaded_runs[0].run_id == "run-1"


@pytest.mark.integration
def test_cleanup_stale_workspaces_removes_old_directories(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.runtime_dir = tmp_path / "runtime"
    settings.service.logs_dir = tmp_path / "logs"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    settings.service.data_dir = tmp_path / "data"
    service = FoundationService(settings)
    service.ensure_runtime()

    stale_dir = settings.service.workspace_root / "stale-run"
    stale_dir.mkdir(parents=True)
    old_timestamp = (
        datetime.now() - timedelta(hours=settings.runtime.stale_workspace_hours + 1)
    ).timestamp()
    stale_dir.touch()
    stale_dir.chmod(0o755)
    os.utime(stale_dir, (old_timestamp, old_timestamp))

    removed = service.cleanup_stale_workspaces()

    assert stale_dir in removed
    assert not stale_dir.exists()


@pytest.mark.integration
def test_mark_stopped_clears_active_runtime_fields(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.runtime_dir = tmp_path / "runtime"
    settings.service.logs_dir = tmp_path / "logs"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    settings.service.data_dir = tmp_path / "data"
    service = FoundationService(settings)
    service.ensure_runtime()

    service.seed_idle_snapshot(pid=1234, status="idle", message="running")

    stopped = service.mark_stopped(last_error="force stop")

    assert stopped.status == "stopped"
    assert stopped.pid is None
    assert stopped.started_at is None
    assert stopped.current_step is None
    assert stopped.current_run_id is None
    assert stopped.current_repo is None
    assert stopped.next_run_at is None
    assert stopped.socket_path is None
    assert stopped.last_error == "force stop"


@pytest.mark.integration
def test_sqlite_store_persists_repository_observations_and_introduced_state(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    store = SqliteStore(settings.database_path)
    candidate = TrendingCandidate(
        full_name="owner/alpha",
        repo_url="https://github.com/owner/alpha",
        rank=1,
    )

    stored = store.upsert_repository_observation(
        candidate,
        seen_at="2026-03-27T00:00:00+00:00",
    )
    store.mark_repository_introduced(
        candidate.full_name,
        introduced_at="2026-03-27T01:00:00+00:00",
    )
    loaded = store.get_repository(candidate.full_name)

    assert stored.full_name == candidate.full_name
    assert stored.last_seen_rank == 1
    assert loaded is not None
    assert loaded.introduced_at == "2026-03-27T01:00:00+00:00"
    assert store.list_introduced_repositories() == {"owner/alpha"}


@pytest.mark.integration
def test_discovery_selection_service_uses_sqlite_store_for_observation_and_suppression(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    store = SqliteStore(settings.database_path)
    service = DiscoverySelectionService(store)
    candidates = [
        TrendingCandidate(
            full_name="owner/alpha",
            repo_url="https://github.com/owner/alpha",
            rank=1,
        ),
        TrendingCandidate(
            full_name="owner/bravo",
            repo_url="https://github.com/owner/bravo",
            rank=2,
        ),
    ]

    first = service.observe_and_select(candidates, seen_at="2026-03-27T00:00:00+00:00")
    assert first.selected == candidates[0]

    store.mark_repository_introduced(
        "owner/alpha",
        introduced_at="2026-03-27T01:00:00+00:00",
    )

    second = service.observe_and_select(candidates, seen_at="2026-03-27T02:00:00+00:00")
    alpha = store.get_repository("owner/alpha")
    bravo = store.get_repository("owner/bravo")

    assert second.selected == candidates[1]
    assert second.skipped_full_names == ("owner/alpha",)
    assert alpha is not None
    assert alpha.first_seen_at == "2026-03-27T00:00:00+00:00"
    assert alpha.last_seen_at == "2026-03-27T02:00:00+00:00"
    assert alpha.introduced_at == "2026-03-27T01:00:00+00:00"
    assert bravo is not None
    assert bravo.first_seen_at == "2026-03-27T00:00:00+00:00"
    assert bravo.last_seen_rank == 2


@pytest.mark.integration
def test_worker_trigger_foundation_records_selection_run_and_snapshot(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
    snapshot = RuntimeSnapshot(
        status="idle",
        current_step="bootstrap-foundation",
        message="ready",
    )
    store.save_snapshot(snapshot)

    def update_snapshot(**changes: object) -> RuntimeSnapshot:
        nonlocal snapshot
        payload = snapshot.to_dict()
        payload.update(changes)
        snapshot = RuntimeSnapshot.from_dict(payload)
        store.save_snapshot(snapshot)
        return snapshot

    response = _run_discovery_selection_foundation(
        {
            "command": "trigger",
            "dry_run": True,
            "candidates": [
                {
                    "full_name": "owner/alpha",
                    "repo_url": "https://github.com/owner/alpha",
                    "rank": 1,
                },
                {
                    "full_name": "owner/bravo",
                    "repo_url": "https://github.com/owner/bravo",
                    "rank": 2,
                },
            ],
        },
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
    )
    runs = store.list_runs(limit=5)
    selected_repo = store.get_repository("owner/alpha")

    assert response["ok"] is True
    assert "selected owner/alpha at rank 1" in str(response["message"])
    assert len(runs) == 1
    assert runs[0].trigger_type == "manual-dry-run"
    assert runs[0].status == "selected"
    assert runs[0].selected_repo == "owner/alpha"
    assert runs[0].selected_rank == 1
    assert selected_repo is not None
    assert selected_repo.first_seen_at is not None
    assert snapshot.status == "idle"
    assert snapshot.current_step == "bootstrap-foundation"
    assert snapshot.last_run_status == "selected"
    assert snapshot.message == "Discovery selection foundation selected owner/alpha at rank 1."
