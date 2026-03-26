from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.application.editorial import EditorialArtifactService
from mghtrend.application.foundation import FoundationService
from mghtrend.application.publication import PublicationService
from mghtrend.application.workspace import (
    MANAGED_WORKSPACE_MARKER,
    WorkspaceInspectionService,
)
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate, TrendingFetchMetadata, TrendingPage
from mghtrend.domain.editorial import (
    EditorialPromptInput,
    EditorialRetentionResult,
    EvidenceHighlight,
    GeneratedEditorialNote,
    RetainedArtifactPaths,
    RetainedEditorialArtifact,
    StructuredEditorialAnalysis,
)
from mghtrend.domain.publication import MinakeepPublicationRequest, PublishedMinakeepNote
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot, utc_now
from mghtrend.domain.workspace import StaticRepositoryEvidence, WorkspaceInspectionResult
from mghtrend.infrastructure.github_trending import parse_trending_repositories
from mghtrend.infrastructure.sqlite_store import SqliteStore
from mghtrend.worker.main import _run_discovery_selection

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _build_valid_markdown_body(source_url: str) -> str:
    repeated = "This repository shows static implementation evidence across the inspected files."
    section_words = " ".join([repeated] * 28)
    return (
        "> AI disclaimer: This note was generated from static repository evidence and should "
        "be reviewed by an operator before publication.\n\n"
        f"Source repository: [owner/fixture]({source_url})\n\n"
        "## What It Does\n\n"
        f"{section_words}\n\n"
        "## Evidence\n\n"
        f"{section_words}\n\n"
        "## Why It Matters\n\n"
        f"{section_words}\n"
    )


def _write_llm_fixture(tmp_path: Path, responses: list[dict[str, object]]) -> Path:
    fixture_path = tmp_path / "fake-llm.json"
    fixture_path.write_text(
        json.dumps({"responses": responses, "requests": []}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return fixture_path


def _read_llm_fixture_requests(fixture_path: Path) -> list[dict[str, object]]:
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    requests = payload.get("requests")
    assert isinstance(requests, list)
    return requests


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


class FakeWorkspaceInspector:
    def inspect_candidate(
        self,
        candidate: TrendingCandidate,
        *,
        run_id: str,
    ) -> WorkspaceInspectionResult:
        return WorkspaceInspectionResult(
            run_id=run_id,
            workspace_path=f"/tmp/{run_id}",
            repository_path=f"/tmp/{run_id}/repo",
            evidence=StaticRepositoryEvidence(
                tree_summary=("README.md",),
            ),
        )


class FakeEditorialRetainer:
    def retain_artifacts(
        self,
        candidate: TrendingCandidate,
        inspection: WorkspaceInspectionResult,
        *,
        dry_run: bool,
        generated_at: str,
    ) -> EditorialRetentionResult:
        return EditorialRetentionResult(
            prompt_input=EditorialPromptInput(
                run_id=inspection.run_id,
                generated_at=generated_at,
                repository_full_name=candidate.full_name,
                repository_url=candidate.repo_url,
                repository_rank=candidate.rank,
                post_language="en",
                evidence=inspection.evidence,
            ),
            retained_artifact=RetainedEditorialArtifact(
                run_id=inspection.run_id,
                repository_full_name=candidate.full_name,
                generated_at=generated_at,
                dry_run=dry_run,
                llm_requested=False,
                paths=RetainedArtifactPaths(
                    artifact_dir=f"/tmp/{inspection.run_id}",
                    prompt_input_path=f"/tmp/{inspection.run_id}/editorial-input.json",
                    analysis_path=f"/tmp/{inspection.run_id}/analysis.json",
                    note_path=f"/tmp/{inspection.run_id}/note.md",
                    metadata_path=f"/tmp/{inspection.run_id}/retained-artifact.json",
                ),
            ),
            analysis=StructuredEditorialAnalysis(
                project_summary="summary",
                project_type="type",
                key_capabilities=("capability",),
                evidence_highlights=(
                    EvidenceHighlight(
                        claim="claim",
                        evidence_paths=("README.md",),
                    ),
                ),
                risks_or_unknowns=("risk",),
            ),
            note=GeneratedEditorialNote(
                title="title",
                markdown_body=_build_valid_markdown_body(candidate.repo_url),
                body_word_count=615,
            ),
        )


class FakePublicationPort:
    def __init__(self, *, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self.requests: list[dict[str, object]] = []

    def publish(self, request: MinakeepPublicationRequest) -> PublishedMinakeepNote:
        self.calls += 1
        self.requests.append(request.to_payload())
        if self.calls <= self.fail_times:
            raise RuntimeError(f"fixture publication failure {self.calls}")
        return PublishedMinakeepNote(
            note_id="note-123",
            owner_url="https://notes.example.com/@owner/note-123",
            public_url=None,
            is_published=False,
        )


def _create_local_git_repository(tmp_path: Path, *, name: str = "fixture-repo") -> Path:
    repo_path = tmp_path / name
    repo_path.mkdir(parents=True)
    (repo_path / "README.md").write_text("# Fixture Repo\n", encoding="utf-8")
    (repo_path / "pyproject.toml").write_text(
        "[project]\nname = 'fixture-repo'\n",
        encoding="utf-8",
    )
    (repo_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (repo_path / "src").mkdir()
    (repo_path / "src" / "main.py").write_text("print('fixture')\n", encoding="utf-8")
    subprocess.run(
        ["git", "init", "--initial-branch=main", str(repo_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_path), "config", "user.name", "Test User"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_path), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_path), "add", "."],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_path), "commit", "-m", "Initial commit"],
        check=True,
        capture_output=True,
        text=True,
    )
    return repo_path


def _write_mock_trending_page(tmp_path: Path, *repo_urls: str) -> Path:
    articles = "\n".join(
        (
            "    <article class=\"Box-row\">\n"
            "      <h2 class=\"h3 lh-condensed\">\n"
            f"        <a href=\"{repo_url}\">{repo_url}</a>\n"
            "      </h2>\n"
            "    </article>"
        )
        for repo_url in repo_urls
    )
    trending_path = tmp_path / "mock-trending.html"
    trending_path.write_text(
        f"<html>\n  <body>\n{articles}\n  </body>\n</html>\n",
        encoding="utf-8",
    )
    return trending_path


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
        published_note_id="note-123",
        published_owner_url="https://notes.example.com/@owner/note-123",
        published_public_url="https://notes.example.com/n/example-note",
    )

    store.save_snapshot(snapshot)
    store.append_run(run)

    loaded_snapshot = store.load_snapshot()
    loaded_runs = store.list_runs(limit=5)

    assert loaded_snapshot.pid == 1234
    assert loaded_snapshot.current_step == "bootstrap"
    assert len(loaded_runs) == 1
    assert loaded_runs[0].run_id == "run-1"
    assert loaded_runs[0].published_note_id == "note-123"
    assert loaded_runs[0].published_owner_url == "https://notes.example.com/@owner/note-123"
    assert loaded_runs[0].published_public_url == "https://notes.example.com/n/example-note"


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
    (stale_dir / MANAGED_WORKSPACE_MARKER).write_text("managed\n", encoding="utf-8")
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
def test_repair_startup_workspaces_removes_fresh_run_directories(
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

    fresh_dir = settings.service.workspace_root / "manual-crash"
    fresh_dir.mkdir(parents=True)
    (fresh_dir / MANAGED_WORKSPACE_MARKER).write_text("managed\n", encoding="utf-8")
    (fresh_dir / "repo").mkdir()

    removed = service.repair_startup_workspaces()

    assert fresh_dir in removed
    assert not fresh_dir.exists()


@pytest.mark.integration
def test_workspace_cleanup_and_startup_repair_skip_unmanaged_directories(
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

    unmanaged_dir = settings.service.workspace_root / "operator-cache"
    unmanaged_dir.mkdir(parents=True)
    old_timestamp = (
        datetime.now() - timedelta(hours=settings.runtime.stale_workspace_hours + 1)
    ).timestamp()
    os.utime(unmanaged_dir, (old_timestamp, old_timestamp))

    removed_stale = service.cleanup_stale_workspaces()
    removed_repair = service.repair_startup_workspaces()

    assert removed_stale == []
    assert removed_repair == []
    assert unmanaged_dir.exists()


@pytest.mark.integration
def test_workspace_cleanup_and_startup_repair_skip_symlinked_entries(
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

    outside_dir = tmp_path / "outside-run"
    outside_dir.mkdir()
    symlinked_child = settings.service.workspace_root / "linked-run"
    symlinked_child.symlink_to(outside_dir, target_is_directory=True)
    old_timestamp = (
        datetime.now() - timedelta(hours=settings.runtime.stale_workspace_hours + 1)
    ).timestamp()
    os.utime(outside_dir, (old_timestamp, old_timestamp))

    removed_stale = service.cleanup_stale_workspaces()
    removed_repair = service.repair_startup_workspaces()

    assert removed_stale == []
    assert removed_repair == []
    assert symlinked_child.is_symlink()
    assert outside_dir.exists()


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
def test_workspace_inspection_service_clones_local_repo_collects_evidence_and_cleans_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    local_repo = _create_local_git_repository(tmp_path)
    settings = load_settings(config_path)
    settings.service.workspace_root = tmp_path / "workspaces"
    service = WorkspaceInspectionService(settings)

    result = service.inspect_candidate(
        TrendingCandidate(
            full_name="owner/fixture",
            repo_url=local_repo.as_uri(),
            rank=1,
        ),
        run_id="manual-test",
    )

    assert result.run_id == "manual-test"
    assert result.clone is not None
    assert result.clone.outcome == "success"
    assert result.clone.depth == 1
    assert result.clone.duration_ms >= 0
    assert result.evidence.readme is not None
    assert result.evidence.readme.path == "README.md"
    assert result.evidence.manifests[0].path == "pyproject.toml"
    assert "src/main.py" in result.evidence.tree_summary
    assert [source.path for source in result.evidence.source_files] == ["src/main.py"]
    assert ".env" not in result.evidence.tree_summary
    assert not (settings.service.workspace_root / "manual-test").exists()


@pytest.mark.integration
def test_editorial_artifact_service_calls_openai_compatible_endpoint_and_retains_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": (
                    "A Python daemon that turns trending repositories into retained notes."
                ),
                "project_type": "operator-facing automation daemon",
                "key_capabilities": [
                    "collects repository evidence without executing repository code",
                    "retains editorial artifacts for audit and troubleshooting",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The README and source files define a CLI-oriented workflow.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The retained evidence cannot prove behavior beyond the inspected "
                        "static files."
                    )
                ],
            },
            {
                "title": "Fixture Repo Retains Editorial Evidence For Operators",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    inspection_service = WorkspaceInspectionService(settings)
    artifact_service = EditorialArtifactService(settings)
    candidate = TrendingCandidate(
        full_name="owner/fixture",
        repo_url=local_repo.as_uri(),
        rank=1,
    )
    inspection = inspection_service.inspect_candidate(candidate, run_id="manual-test")

    retained = artifact_service.retain_artifacts(
        candidate,
        inspection,
        dry_run=True,
        generated_at="2026-03-27T00:00:00+00:00",
    )

    prompt_input_path = Path(retained.retained_artifact.paths.prompt_input_path)
    analysis_path = Path(retained.retained_artifact.paths.analysis_path)
    note_path = Path(retained.retained_artifact.paths.note_path)
    metadata_path = Path(retained.retained_artifact.paths.metadata_path)
    requests = _read_llm_fixture_requests(llm_fixture_path)
    first_user_payload = json.loads(str(requests[0]["user_prompt"]))
    second_user_payload = json.loads(str(requests[1]["user_prompt"]))

    assert prompt_input_path.is_file()
    assert analysis_path.is_file()
    assert note_path.is_file()
    assert metadata_path.is_file()
    assert retained.prompt_input.repository_full_name == "owner/fixture"
    assert retained.prompt_input.evidence.readme is not None
    assert retained.retained_artifact.llm_requested is True
    assert len(requests) == 2
    assert requests[0]["model"] == "gpt-test"
    assert requests[0]["token_supplied"] is True
    assert first_user_payload["task"] == "analyze_repository_evidence"
    assert first_user_payload["structured_evidence"]["readme"]["path"] == "README.md"
    assert second_user_payload["task"] == "draft_repository_note"
    assert "structured_analysis" in second_user_payload
    assert "structured_evidence" not in second_user_payload
    assert "Fixture Repo Retains Editorial Evidence For Operators" in note_path.read_text(
        encoding="utf-8"
    )
    assert "AI disclaimer" in note_path.read_text(encoding="utf-8")
    assert '"project_type": "operator-facing automation daemon"' in analysis_path.read_text(
        encoding="utf-8"
    )
    assert '"repository_full_name": "owner/fixture"' in prompt_input_path.read_text(
        encoding="utf-8"
    )


@pytest.mark.integration
def test_workspace_inspection_service_cleans_failed_workspace(
    tmp_path: Path,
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
    service = WorkspaceInspectionService(settings)

    with pytest.raises(RuntimeError, match="git clone failed"):
        service.inspect_candidate(
            TrendingCandidate(
                full_name="owner/missing",
                repo_url=(tmp_path / "missing-repo").as_uri(),
                rank=1,
            ),
            run_id="manual-failure",
        )

    assert not (settings.service.workspace_root / "manual-failure").exists()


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
        run_id="run-1",
        note_id="note-123",
        owner_url="https://notes.example.com/@owner/note-123",
        public_url="https://notes.example.com/n/example-note",
    )
    loaded = store.get_repository(candidate.full_name)

    assert stored.full_name == candidate.full_name
    assert stored.last_seen_rank == 1
    assert loaded is not None
    assert loaded.introduced_at == "2026-03-27T01:00:00+00:00"
    assert loaded.last_published_run_id == "run-1"
    assert loaded.last_published_note_id == "note-123"
    assert loaded.last_published_owner_url == "https://notes.example.com/@owner/note-123"
    assert loaded.last_published_public_url == "https://notes.example.com/n/example-note"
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
def test_worker_trigger_from_mock_trending_fetch_reaches_editorial_retention(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path, name="owner-one/project-alpha")
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A fixture repository used to prove mocked trending retention.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "can be discovered from a mocked trending page",
                    "retains validated editorial artifacts after inspection",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fixture includes README and source evidence for analysis.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The repository is intentionally small and only exercises "
                        "the deterministic test flow."
                    )
                ],
            },
            {
                "title": "Mock Trending Selection Reaches Editorial Retention",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    trending_path = _write_mock_trending_page(tmp_path, local_repo.as_uri())
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    settings.github.trending_url = trending_path.as_uri()
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
    fetcher = FakeTrendingFetcher(trending_path.read_text(encoding="utf-8"))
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
        parser=parse_trending_repositories,
    )
    runs = store.list_runs(limit=5)
    selected_repo = store.get_repository("owner-one/project-alpha")

    assert response["ok"] is True
    assert response["fetch"] == {
        "requested_url": trending_path.as_uri(),
        "final_url": trending_path.as_uri(),
        "fetched_at": "2026-03-27T00:00:00+00:00",
        "status_code": 200,
        "content_type": "text/html",
        "content_length": len(fetcher.html.encode("utf-8")),
    }
    assert "retained editorial artifacts for owner-one/project-alpha" in str(response["message"])
    assert response["inspection"] is not None
    assert response["inspection"]["clone"]["outcome"] == "success"
    assert response["editorial"]["retained_artifact"]["llm_requested"] is True
    assert Path(response["editorial"]["retained_artifact"]["paths"]["analysis_path"]).is_file()
    assert len(runs) == 1
    assert runs[0].trigger_type == "manual-dry-run"
    assert runs[0].status == "artifact-retained"
    assert runs[0].selected_repo == "owner-one/project-alpha"
    assert runs[0].selected_rank == 1
    assert runs[0].note_path is not None
    assert selected_repo is not None
    assert selected_repo.first_seen_at is not None
    assert snapshot.status == "idle"
    assert snapshot.current_step == "editorial-artifacts"
    assert snapshot.last_run_status == "artifact-retained"
    assert snapshot.message == "Editorial artifacts retained for owner-one/project-alpha."
    assert len(_read_llm_fixture_requests(llm_fixture_path)) == 2


@pytest.mark.integration
def test_worker_trigger_retains_editorial_artifacts_for_local_candidate_and_cleans_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A repository fixture that exposes the retained-artifact flow.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "provides README and source evidence",
                    "supports retained editorial generation tests",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fixture contains both README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The fixture is intentionally small and does not represent full "
                        "production complexity."
                    )
                ],
            },
            {
                "title": "Fixture Repo Exercises Retained Editorial Generation",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
    publication_port = FakePublicationPort()
    publication_service = PublicationService(settings, publisher=publication_port)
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
            "candidates": [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                }
            ],
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
        note_publisher=publication_service,
    )
    runs = store.list_runs(limit=5)
    repository = store.get_repository("owner/fixture")

    assert response["ok"] is True
    assert "retained editorial artifacts for owner/fixture" in str(response["message"])
    assert response["inspection"] is not None
    assert response["inspection"]["clone"]["outcome"] == "success"
    assert response["inspection"]["evidence"]["source_files"][0]["path"] == "src/main.py"
    assert response["editorial"]["retained_artifact"]["llm_requested"] is True
    assert Path(response["editorial"]["retained_artifact"]["paths"]["note_path"]).is_file()
    assert Path(response["editorial"]["retained_artifact"]["paths"]["analysis_path"]).is_file()
    assert len(runs) == 1
    assert runs[0].status == "artifact-retained"
    assert runs[0].selected_repo == "owner/fixture"
    assert runs[0].note_path is not None
    assert runs[0].published_note_id is None
    assert repository is not None
    assert repository.introduced_at is None
    assert publication_port.calls == 0
    assert publication_port.requests == []
    assert snapshot.current_step == "editorial-artifacts"
    assert snapshot.last_run_status == "artifact-retained"
    assert snapshot.message == "Editorial artifacts retained for owner/fixture."
    assert len(_read_llm_fixture_requests(llm_fixture_path)) == 2
    assert not any(settings.service.workspace_root.iterdir())


@pytest.mark.integration
def test_worker_trigger_publishes_note_and_marks_repository_introduced(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A repository fixture that exercises publication success.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "produces a retained note before publication",
                    "marks the repository introduced only after Minakeep succeeds",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fixture contains README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The fixture exists to keep publication coverage deterministic."
                ],
            },
            {
                "title": "Fixture Repo Publishes a Private Minakeep Note",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
    publication_port = FakePublicationPort()
    publication_service = PublicationService(settings, publisher=publication_port)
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
            "candidates": [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                }
            ],
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
        note_publisher=publication_service,
    )
    runs = store.list_runs(limit=5)
    repository = store.get_repository("owner/fixture")

    assert response["ok"] is True
    assert "published Minakeep note for owner/fixture" in str(response["message"])
    assert response["publication"] == {
        "note_id": "note-123",
        "owner_url": "https://notes.example.com/@owner/note-123",
        "public_url": None,
        "is_published": False,
    }
    assert len(runs) == 1
    assert runs[0].status == "published"
    assert runs[0].note_path is not None
    assert runs[0].published_note_id == "note-123"
    assert runs[0].published_owner_url == "https://notes.example.com/@owner/note-123"
    assert runs[0].published_public_url is None
    assert repository is not None
    assert repository.introduced_at is not None
    assert repository.last_published_run_id == runs[0].run_id
    assert repository.last_published_note_id == "note-123"
    assert publication_port.requests == [
        {
            "title": "Fixture Repo Publishes a Private Minakeep Note",
            "markdown": _build_valid_markdown_body(local_repo.as_uri()).rstrip(),
        }
    ]
    assert snapshot.current_step == "minakeep-publication"
    assert snapshot.last_run_status == "published"
    assert snapshot.message == "Minakeep publication completed for owner/fixture."


@pytest.mark.integration
def test_worker_trigger_does_not_mark_repository_introduced_when_publication_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A repository fixture that exercises publication failure.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "retains a note before publication fails",
                    "keeps repository history unintroduced after retry exhaustion",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fixture contains README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The fixture exists to prove the non-introduction failure path."
                ],
            },
            {
                "title": "Fixture Repo Fails Minakeep Publication",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    settings.publisher.max_retries = 3
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
    publication_port = FakePublicationPort(fail_times=3)
    publication_service = PublicationService(settings, publisher=publication_port)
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
            "candidates": [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                }
            ],
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
        note_publisher=publication_service,
    )
    runs = store.list_runs(limit=5)
    repository = store.get_repository("owner/fixture")

    assert response["ok"] is False
    assert (
        "Minakeep publication failed after 3 attempt(s): fixture publication failure 3"
        in str(response["message"])
    )
    assert len(runs) == 1
    assert runs[0].status == "failed"
    assert runs[0].note_path is not None
    assert runs[0].published_note_id is None
    assert runs[0].error_message == (
        "Minakeep publication failed after 3 attempt(s): fixture publication failure 3"
    )
    assert repository is not None
    assert repository.introduced_at is None
    assert repository.last_published_note_id is None
    assert publication_port.calls == 3
    assert snapshot.current_step == "minakeep-publication"
    assert snapshot.last_run_status == "failed"
    assert snapshot.message == "Minakeep publication failed for owner/fixture."
    assert snapshot.last_error == (
        "Minakeep publication failed after 3 attempt(s): fixture publication failure 3"
    )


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
        workspace_inspector=FakeWorkspaceInspector(),
        editorial_retainer=FakeEditorialRetainer(),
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
        workspace_inspector=FakeWorkspaceInspector(),
        editorial_retainer=FakeEditorialRetainer(),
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
    assert at_boundary["inspection"]["evidence"]["tree_summary"] == ["README.md"]
    assert at_boundary["editorial"]["retained_artifact"]["llm_requested"] is False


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


@pytest.mark.integration
def test_worker_trigger_retains_failure_metadata_when_note_validation_breaks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A fixture repository that reaches editorial note validation.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "produces valid structured analysis",
                    "lets tests prove retained failure metadata for troubleshooting",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fixture includes README and source evidence for analysis.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The fixture intentionally returns an invalid note body in the second LLM step."
                ],
            },
            {
                "title": "Fixture Repo Produces Invalid Editorial Output",
                "markdown_body": (
                    "Source repository: [owner/fixture]"
                    f"({local_repo.as_uri()})\n\n"
                    "## What It Does\n\nToo short.\n\n"
                    "## Evidence\n\nStill too short.\n\n"
                    "## Why It Matters\n\nMissing the disclaimer on purpose.\n"
                ),
            },
        ],
    )
    monkeypatch.setenv("LLM_BASE", llm_fixture_path.as_uri())
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")

    settings = load_settings(config_path)
    settings.service.data_dir = tmp_path / "data"
    settings.service.workspace_root = tmp_path / "workspaces"
    settings.service.artifacts_dir = tmp_path / "artifacts"
    store = SqliteStore(settings.database_path)
    discovery_service = DiscoverySelectionService(store)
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
            "candidates": [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                }
            ],
        },
        settings=settings,
        store=store,
        discovery_service=discovery_service,
        update_snapshot=update_snapshot,
    )
    runs = store.list_runs(limit=5)
    artifact_dir = settings.service.artifacts_dir / runs[0].run_id
    metadata_path = artifact_dir / "retained-artifact.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    assert response["ok"] is False
    assert "Generated note body must include an AI disclaimer." in str(response["message"])
    assert str(metadata_path) in str(response["message"])
    assert len(runs) == 1
    assert runs[0].status == "failed"
    assert runs[0].selected_repo == "owner/fixture"
    assert runs[0].note_path is None
    assert runs[0].error_message is not None
    assert str(metadata_path) in runs[0].error_message
    assert (artifact_dir / "editorial-input.json").is_file()
    assert (artifact_dir / "analysis.json").is_file()
    assert not (artifact_dir / "note.md").exists()
    assert metadata["status"] == "failed"
    assert metadata["failure_stage"] == "note-generation"
    assert metadata["error_message"] == "Generated note body must include an AI disclaimer."
    assert snapshot.status == "idle"
    assert snapshot.current_step == "editorial-artifacts"
    assert snapshot.last_run_status == "failed"
    assert snapshot.last_error is not None
    assert str(metadata_path) in snapshot.last_error
