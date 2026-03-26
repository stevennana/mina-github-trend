from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.application.foundation import FoundationService
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate, TrendingFetchMetadata, TrendingPage
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot, utc_now
from mghtrend.infrastructure.sqlite_store import SqliteStore
from mghtrend.worker.main import _run_discovery_selection

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class FakeTrendingFetcher:
    def __init__(self, html: str) -> None:
        self.html = html

    def fetch(self, *, url: str, timeout_sec: int) -> TrendingPage:
        assert timeout_sec > 0
        return TrendingPage(
            metadata=TrendingFetchMetadata(
                requested_url=url,
                final_url=url,
                fetched_at="2026-03-27T00:00:00+00:00",
                status_code=200,
                content_type="text/html",
                content_length=len(self.html.encode("utf-8")),
            ),
            html=self.html,
        )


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
def test_discovery_selection_service_skips_repositories_in_retry_cooldown(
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

    service.remember_candidates(candidates, seen_at="2026-03-27T00:00:00+00:00")
    retry_after = store.mark_repository_retry_cooldown(
        "owner/alpha",
        failed_at="2026-03-27T00:00:00+00:00",
    )

    during_cooldown = service.select_candidate(
        candidates,
        seen_at="2026-03-27T12:00:00+00:00",
    )
    after_cooldown = service.select_candidate(
        candidates,
        seen_at="2026-03-28T00:00:00+00:00",
    )
    alpha = store.get_repository("owner/alpha")

    assert during_cooldown.selected == candidates[1]
    assert during_cooldown.skipped_full_names == ("owner/alpha",)
    assert after_cooldown.selected == candidates[0]
    assert alpha is not None
    assert retry_after == "2026-03-28T00:00:00+00:00"
    assert alpha.retry_after == "2026-03-28T00:00:00+00:00"
    assert store.list_retry_suppressed_repositories(
        as_of="2026-03-27T12:00:00+00:00"
    ) == {"owner/alpha"}
    assert store.list_retry_suppressed_repositories(
        as_of="2026-03-28T00:00:00+00:00"
    ) == set()


@pytest.mark.integration
def test_worker_trigger_records_selection_run_and_snapshot_from_live_trending_fetch(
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
    fetcher = FakeTrendingFetcher(
        (FIXTURES / "trending-standard.html").read_text(encoding="utf-8")
    )
    snapshot = RuntimeSnapshot(
        status="idle",
        current_step="discovery-selection",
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

    response = _run_discovery_selection(
        {
            "command": "trigger",
            "dry_run": True,
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
        fetcher=fetcher,
    )
    runs = store.list_runs(limit=5)
    selected_repo = store.get_repository("owner-one/project-alpha")

    assert response["ok"] is True
    assert response["fetch"] == {
        "requested_url": "https://github.com/trending",
        "final_url": "https://github.com/trending",
        "fetched_at": "2026-03-27T00:00:00+00:00",
        "status_code": 200,
        "content_type": "text/html",
        "content_length": len(fetcher.html.encode("utf-8")),
    }
    assert "selected owner-one/project-alpha at rank 1" in str(response["message"])
    assert len(runs) == 1
    assert runs[0].trigger_type == "manual-dry-run"
    assert runs[0].status == "selected"
    assert runs[0].selected_repo == "owner-one/project-alpha"
    assert runs[0].selected_rank == 1
    assert selected_repo is not None
    assert selected_repo.first_seen_at is not None
    assert snapshot.status == "idle"
    assert snapshot.current_step == "discovery-selection"
    assert snapshot.last_run_status == "selected"
    assert snapshot.message == "Trending discovery selected owner-one/project-alpha at rank 1."


@pytest.mark.integration
def test_worker_trigger_respects_retry_cooldown_until_exact_boundary(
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
        current_step="discovery-selection",
        message="ready",
    )
    store.save_snapshot(snapshot)

    candidates = [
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
    ]
    store.upsert_repository_observation(
        TrendingCandidate.from_dict(candidates[0]),
        seen_at="2026-03-27T00:00:00+00:00",
    )
    store.mark_repository_retry_cooldown(
        "owner/alpha",
        failed_at="2026-03-27T00:00:00+00:00",
    )

    def update_snapshot(**changes: object) -> RuntimeSnapshot:
        nonlocal snapshot
        payload = snapshot.to_dict()
        payload.update(changes)
        snapshot = RuntimeSnapshot.from_dict(payload)
        store.save_snapshot(snapshot)
        return snapshot

    timestamps = iter(
        [
            "2026-03-27T23:59:59+00:00",
            "2026-03-27T23:59:59+00:00",
            "2026-03-28T00:00:00+00:00",
            "2026-03-28T00:00:00+00:00",
        ]
    )
    monkeypatch.setattr("mghtrend.worker.main.utc_now", lambda: next(timestamps))

    during_cooldown = _run_discovery_selection(
        {
            "command": "trigger",
            "dry_run": True,
            "candidates": candidates,
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
    )
    at_boundary = _run_discovery_selection(
        {
            "command": "trigger",
            "dry_run": True,
            "candidates": candidates,
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
    )

    assert during_cooldown["ok"] is True
    assert during_cooldown["decision"] == {
        "reason": "selected",
        "selected": candidates[1],
        "skipped_full_names": ["owner/alpha"],
    }
    assert at_boundary["ok"] is True
    assert at_boundary["decision"] == {
        "reason": "selected",
        "selected": candidates[0],
        "skipped_full_names": [],
    }


@pytest.mark.integration
def test_worker_trigger_returns_failed_run_and_logs_fetch_metadata_when_parsing_breaks(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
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
    fetcher = FakeTrendingFetcher("<html><body><h2>No repository links here</h2></body></html>")
    snapshot = RuntimeSnapshot(
        status="idle",
        current_step="discovery-selection",
        message="ready",
    )
    store.save_snapshot(snapshot)
    caplog.set_level("ERROR")

    def update_snapshot(**changes: object) -> RuntimeSnapshot:
        nonlocal snapshot
        payload = snapshot.to_dict()
        payload.update(changes)
        snapshot = RuntimeSnapshot.from_dict(payload)
        store.save_snapshot(snapshot)
        return snapshot

    response = _run_discovery_selection(
        {
            "command": "trigger",
            "dry_run": True,
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
        fetcher=fetcher,
    )
    runs = store.list_runs(limit=5)

    assert response["ok"] is False
    assert response["fetch"] is not None
    assert "No repository candidates were found" in str(response["message"])
    assert len(runs) == 1
    assert runs[0].status == "failed"
    assert "status=200" in str(runs[0].error_message)
    assert "content_type=text/html" in str(runs[0].error_message)
    assert snapshot.status == "idle"
    assert snapshot.current_step == "discovery-selection"
    assert snapshot.last_run_status == "failed"
    assert "status=200" in caplog.text
