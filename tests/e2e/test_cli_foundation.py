from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mghtrend.application.workspace import MANAGED_WORKSPACE_MARKER
from mghtrend.cli.app import app
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.runtime import RunRecord
from mghtrend.infrastructure.sqlite_store import SqliteStore

runner = CliRunner()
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


def _write_minakeep_fixture(tmp_path: Path, responses: list[dict[str, object]]) -> Path:
    fixture_path = tmp_path / "fake-minakeep.json"
    fixture_path.write_text(
        json.dumps({"responses": responses, "requests": []}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return fixture_path


def _read_minakeep_fixture_requests(fixture_path: Path) -> list[dict[str, object]]:
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    requests = payload.get("requests")
    assert isinstance(requests, list)
    return requests


def _compact_output(text: str) -> str:
    return "".join(text.split())


def _set_env(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    config_path: Path,
    *,
    llm_base: str = "https://llm.example.com/v1",
) -> None:
    monkeypatch.setenv("MGHTREND_CONFIG", str(config_path))
    monkeypatch.setenv("MGHTREND_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MGHTREND_LOGS_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("MGHTREND_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("MGHTREND_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("MGHTREND_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setenv("LLM_BASE", llm_base)
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")


def _runtime_env(
    tmp_path: Path,
    config_path: Path,
    *,
    llm_base: str = "https://llm.example.com/v1",
) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "MGHTREND_CONFIG": str(config_path),
            "MGHTREND_DATA_DIR": str(tmp_path / "data"),
            "MGHTREND_LOGS_DIR": str(tmp_path / "logs"),
            "MGHTREND_RUNTIME_DIR": str(tmp_path / "runtime"),
            "MGHTREND_ARTIFACTS_DIR": str(tmp_path / "artifacts"),
            "MGHTREND_WORKSPACE_ROOT": str(tmp_path / "workspaces"),
            "LLM_BASE": llm_base,
            "TOKEN": "secret-token",
            "MODEL": "gpt-test",
            "SITE_URL": "https://notes.example.com",
            "API_KEY": "secret-key",
        }
    )
    src_root = str(Path(__file__).resolve().parents[2] / "src")
    env["PYTHONPATH"] = (
        f"{src_root}{os.pathsep}{env['PYTHONPATH']}"
        if "PYTHONPATH" in env
        else src_root
    )
    return env


def _installed_script_env(
    tmp_path: Path,
    config_path: Path,
    *,
    llm_base: str = "https://llm.example.com/v1",
) -> dict[str, str]:
    env = _runtime_env(tmp_path, config_path, llm_base=llm_base)
    script_dir = Path(sys.executable).parent
    env["PATH"] = f"{script_dir}{os.pathsep}{env['PATH']}"
    return env


def _wait_until(predicate: Callable[[], bool], *, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise AssertionError("Condition was not met before timeout.")


def _heartbeat_fresh(heartbeat_file: Path, *, max_age_seconds: float = 3.0) -> bool:
    if not heartbeat_file.exists():
        return False
    age_seconds = time.time() - heartbeat_file.stat().st_mtime
    return age_seconds <= max_age_seconds


def _set_trending_url(config_path: Path, trending_url: str) -> None:
    content = config_path.read_text(encoding="utf-8")
    updated = content.replace(
        'trending_url = "https://github.com/trending"',
        f'trending_url = "{trending_url}"',
    )
    config_path.write_text(updated, encoding="utf-8")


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


@pytest.mark.e2e
def test_cli_init_validate_and_show_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    assert config_path.exists()

    validate_result = runner.invoke(app, ["validate-config", "--config", str(config_path)])
    assert validate_result.exit_code == 0
    assert "Validation" in validate_result.stdout

    show_config_result = runner.invoke(app, ["show-config", "--config", str(config_path)])
    assert show_config_result.exit_code == 0
    assert "***REDACTED***" in show_config_result.stdout


@pytest.mark.e2e
def test_run_rejects_directory_config_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_dir = tmp_path / "config" / "mghtrend.toml"
    config_dir.mkdir(parents=True)
    _set_env(monkeypatch, tmp_path, config_dir)

    result = runner.invoke(app, ["run", "--once", "--config", str(config_dir)])

    assert result.exit_code == 2
    assert "Expected a TOML file at" in result.stdout
    assert "config/mghtrend.toml.example" in result.stdout


@pytest.mark.e2e
def test_doctor_reports_runtime_paths_under_operator_control(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    settings = load_settings(config_path)
    doctor_result = runner.invoke(app, ["doctor", "--config", str(config_path)])
    compact_output = _compact_output(doctor_result.stdout)

    assert doctor_result.exit_code == 0
    assert "Doctor summary" in doctor_result.stdout
    assert "Doctor checks" in doctor_result.stdout
    assert str(config_path) in compact_output
    assert str(settings.database_path) in compact_output
    assert str(settings.socket_path) in compact_output
    assert str(settings.pid_file) in compact_output
    assert str(settings.service.data_dir) in compact_output
    assert str(settings.service.logs_dir) in compact_output
    assert str(settings.service.runtime_dir) in compact_output
    assert str(settings.service.artifacts_dir) in compact_output
    assert str(settings.service.workspace_root) in compact_output


@pytest.mark.e2e
def test_installed_mghtrend_script_supports_foreground_smoke_with_log_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    log_file = tmp_path / "logs" / "daemon.log"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    env = _installed_script_env(tmp_path, config_path)

    result = subprocess.run(
        [
            "mghtrend",
            "run",
            "--once",
            "--config",
            str(config_path),
            "--log-file",
            str(log_file),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert log_file.exists()
    assert "Bootstrap smoke completed" in log_file.read_text(encoding="utf-8")


@pytest.mark.e2e
def test_installed_mghtrend_script_exposes_operator_flow_for_app_style_mounts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app_root = tmp_path / "app"
    config_path = app_root / "config" / "mghtrend.toml"
    log_file = app_root / "logs" / "daemon.log"
    pid_file = app_root / "runtime" / "mghtrend.pid"
    _set_env(monkeypatch, app_root, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    settings = load_settings(config_path)
    env = _installed_script_env(app_root, config_path)

    doctor_result = subprocess.run(
        ["mghtrend", "doctor", "--config", str(config_path)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    compact_doctor = _compact_output(doctor_result.stdout)
    assert doctor_result.returncode == 0, doctor_result.stderr
    assert "Doctor summary" in doctor_result.stdout
    assert "Doctor checks" in doctor_result.stdout
    assert str(config_path) in compact_doctor
    assert str(settings.database_path) in compact_doctor
    assert str(settings.socket_path) in compact_doctor
    assert str(settings.pid_file) in compact_doctor
    assert str(settings.service.data_dir) in compact_doctor
    assert str(settings.service.logs_dir) in compact_doctor
    assert str(settings.service.runtime_dir) in compact_doctor
    assert str(settings.service.artifacts_dir) in compact_doctor
    assert str(settings.service.workspace_root) in compact_doctor

    process = subprocess.Popen(
        [
            "mghtrend",
            "run",
            "--config",
            str(config_path),
            "--log-file",
            str(log_file),
        ],
        env=env,
        start_new_session=True,
    )
    try:
        _wait_until(pid_file.exists)
        _wait_until(
            lambda: log_file.exists()
            and "Daemon control endpoint ready" in log_file.read_text(encoding="utf-8")
        )

        status_result = subprocess.run(
            ["mghtrend", "status", "--config", str(config_path)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert status_result.returncode == 0, status_result.stderr
        assert "Daemon status" in status_result.stdout
        assert "idle" in status_result.stdout

        logs_result = subprocess.run(
            ["mghtrend", "logs", "--config", str(config_path)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        compact_logs = _compact_output(logs_result.stdout)
        assert logs_result.returncode == 0, logs_result.stderr
        assert str(log_file) in compact_logs
        assert "Daemon control endpoint ready" in logs_result.stdout

        stop_result = subprocess.run(
            ["mghtrend", "stop", "--config", str(config_path)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert stop_result.returncode == 0, stop_result.stderr
        assert "Daemon stopped" in stop_result.stdout
        _wait_until(lambda: process.poll() is not None)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            _wait_until(lambda: process.poll() is not None)

    assert process.returncode == 0
    assert not pid_file.exists()


@pytest.mark.e2e
def test_background_daemon_lifecycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "Daemon status" in status_result.stdout
        assert "idle" in status_result.stdout
        assert "discovery-selection" in status_result.stdout

        current_result = runner.invoke(app, ["current", "--config", str(config_path)])
        assert current_result.exit_code == 0
        assert "Current activity" in current_result.stdout
        assert "discovery-selection" in current_result.stdout
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())

    stopped_result = runner.invoke(app, ["status", "--config", str(config_path)])
    assert stopped_result.exit_code == 0
    assert "stopped" in stopped_result.stdout


@pytest.mark.e2e
def test_trigger_with_local_repo_candidate_retains_editorial_artifacts_and_cleans_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    candidates_file = tmp_path / "candidates.json"
    artifacts_dir = tmp_path / "artifacts"
    workspace_root = tmp_path / "workspaces"
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A fixture repository that exercises editorial retention.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "provides static evidence for editorial prompts",
                    "supports deterministic CLI trigger coverage",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository includes both README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The fixture is intentionally narrow and only covers the "
                        "retained-artifact slice."
                    )
                ],
            },
            {
                "title": "Fixture Repo Produces Retained Editorial Artifacts",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    minakeep_fixture_path = _write_minakeep_fixture(
        tmp_path,
        [
            {
                "note": {
                    "id": "note-should-not-be-created",
                    "isPublished": False,
                },
                "ownerUrl": "https://notes.example.com/@owner/note-should-not-be-created",
                "publicUrl": None,
            }
        ],
    )
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())
    monkeypatch.setenv("SITE_URL", minakeep_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    candidates_file.write_text(
        json.dumps(
            [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                },
            ]
        ),
        encoding="utf-8",
    )

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--dry-run",
                "--candidates-file",
                str(candidates_file),
            ],
        )
        assert trigger_result.exit_code == 0
        assert "retained editorial artifacts for owner/fixture" in trigger_result.stdout

        history_result = runner.invoke(app, ["history", "--config", str(config_path)])
        assert history_result.exit_code == 0
        assert "Run history" in history_result.stdout
        compact_history = _compact_output(history_result.stdout)

        settings = load_settings(config_path)
        runs = SqliteStore(settings.database_path).list_runs(limit=5)
        assert len(runs) == 1
        assert runs[0].trigger_type == "manual-dry-run"
        assert runs[0].status == "artifact-retained"
        assert runs[0].selected_repo == "owner/fixture"
        assert runs[0].note_path is not None
        assert Path(runs[0].note_path).is_file()
        assert str(Path(runs[0].note_path)) in compact_history
        assert (artifacts_dir / runs[0].run_id / "editorial-input.json").is_file()
        assert (artifacts_dir / runs[0].run_id / "analysis.json").is_file()
        assert len(_read_llm_fixture_requests(llm_fixture_path)) == 2
        assert _read_minakeep_fixture_requests(minakeep_fixture_path) == []
        assert "AI disclaimer" in Path(runs[0].note_path).read_text(encoding="utf-8")

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "idle" in status_result.stdout
        assert "artifact-retained" in status_result.stdout
        assert "editorial-artifacts" in status_result.stdout
        assert not any(workspace_root.iterdir())
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_trigger_failure_surfaces_retained_artifact_metadata_in_history(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    candidates_file = tmp_path / "candidates.json"
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": (
                    "A fixture repository that reaches the note validation failure path."
                ),
                "project_type": "fixture repository",
                "key_capabilities": [
                    "returns valid structured analysis",
                    "exposes retained failure metadata through the CLI history surface",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository includes README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The second LLM response is intentionally invalid to exercise troubleshooting."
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
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    candidates_file.write_text(
        json.dumps(
            [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                },
            ]
        ),
        encoding="utf-8",
    )

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--dry-run",
                "--candidates-file",
                str(candidates_file),
            ],
        )
        assert trigger_result.exit_code == 2
        assert (
            _compact_output("Generated note body must include an AI disclaimer.")
            in _compact_output(trigger_result.stdout)
        )
        assert _compact_output("retained-artifact.json") in _compact_output(trigger_result.stdout)

        history_result = runner.invoke(app, ["history", "--config", str(config_path)])
        assert history_result.exit_code == 0
        assert "failed" in history_result.stdout
        assert (
            _compact_output("Generated note body must include an AI disclaimer.")
            in _compact_output(history_result.stdout)
        )
        assert _compact_output("retained-artifact.json") in _compact_output(history_result.stdout)

        settings = load_settings(config_path)
        runs = SqliteStore(settings.database_path).list_runs(limit=5)
        assert len(runs) == 1
        assert runs[0].status == "failed"
        assert runs[0].note_path is None
        assert runs[0].error_message is not None
        assert "retained-artifact.json" in runs[0].error_message

        metadata_path = settings.service.artifacts_dir / runs[0].run_id / "retained-artifact.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        assert metadata["status"] == "failed"
        assert metadata["failure_stage"] == "note-generation"
        assert metadata["error_message"] == "Generated note body must include an AI disclaimer."
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_history_surfaces_persisted_publication_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    settings = load_settings(config_path)
    store = SqliteStore(settings.database_path)
    store.append_run(
        RunRecord(
            run_id="manual-published",
            trigger_type="manual",
            status="published",
            started_at="2026-03-27T00:00:00+00:00",
            ended_at="2026-03-27T00:05:00+00:00",
            selected_repo="owner/fixture",
            note_path=str(tmp_path / "artifacts" / "manual-published" / "note.md"),
            published_note_id="note-123",
            published_owner_url="https://notes.example.com/@owner/note-123",
            published_public_url="https://notes.example.com/n/example-note",
        )
    )

    history_result = runner.invoke(app, ["history", "--config", str(config_path)])

    assert history_result.exit_code == 0
    compact_history = _compact_output(history_result.stdout)
    assert "Run history" in history_result.stdout
    assert _compact_output("published note id: note-123") in compact_history
    assert (
        _compact_output("owner url: https://notes.example.com/@owner/note-123")
        in compact_history
    )
    assert (
        _compact_output("public url: https://notes.example.com/n/example-note")
        in compact_history
    )


@pytest.mark.e2e
def test_trigger_real_run_publishes_note_and_marks_repository_introduced(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    candidates_file = tmp_path / "candidates.json"
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A fixture repository that exercises Minakeep publication.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "produces a retained note before publication",
                    "marks the repository introduced after a successful publish",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository includes README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The fixture is intentionally narrow and exists for deterministic coverage."
                ],
            },
            {
                "title": "Fixture Repo Publishes a Private Minakeep Note",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    minakeep_fixture_path = _write_minakeep_fixture(
        tmp_path,
        [
            {
                "note": {
                    "id": "note-123",
                    "isPublished": False,
                },
                "ownerUrl": "https://notes.example.com/@owner/note-123",
                "publicUrl": None,
            }
        ],
    )
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())
    monkeypatch.setenv("SITE_URL", minakeep_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    candidates_file.write_text(
        json.dumps(
            [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                },
            ]
        ),
        encoding="utf-8",
    )

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--candidates-file",
                str(candidates_file),
            ],
        )
        assert trigger_result.exit_code == 0
        assert "published Minakeep note for owner/fixture" in trigger_result.stdout

        settings = load_settings(config_path)
        store = SqliteStore(settings.database_path)
        runs = store.list_runs(limit=5)
        repository = store.get_repository("owner/fixture")
        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        history_result = runner.invoke(app, ["history", "--config", str(config_path)])

        assert status_result.exit_code == 0
        assert "published" in status_result.stdout
        assert "minakeep-publication" in status_result.stdout
        assert history_result.exit_code == 0
        assert "published note id: note-123" in history_result.stdout
        assert len(runs) == 1
        assert runs[0].status == "published"
        assert runs[0].note_path is not None
        assert runs[0].published_note_id == "note-123"
        assert runs[0].published_owner_url == "https://notes.example.com/@owner/note-123"
        assert repository is not None
        assert repository.introduced_at is not None
        assert repository.last_published_note_id == "note-123"
        assert _read_minakeep_fixture_requests(minakeep_fixture_path) == [
            {
                "path": "/api/open/notes",
                "api_key_supplied": True,
                "payload": {
                    "title": "Fixture Repo Publishes a Private Minakeep Note",
                    "markdown": _build_valid_markdown_body(local_repo.as_uri()).rstrip(),
                },
            }
        ]
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_trigger_real_run_failure_does_not_mark_repository_introduced(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    candidates_file = tmp_path / "candidates.json"
    local_repo = _create_local_git_repository(tmp_path)
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": "A fixture repository that exercises Minakeep failure.",
                "project_type": "fixture repository",
                "key_capabilities": [
                    "produces a retained note before publication fails",
                    "keeps repository history unintroduced after retry exhaustion",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository includes README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    "The fixture is intentionally narrow and exists for deterministic coverage."
                ],
            },
            {
                "title": "Fixture Repo Fails Minakeep Publication",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    minakeep_fixture_path = _write_minakeep_fixture(
        tmp_path,
        [
            {"fixture_error": "fixture publication failure 1"},
            {"fixture_error": "fixture publication failure 2"},
            {"fixture_error": "fixture publication failure 3"},
        ],
    )
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())
    monkeypatch.setenv("SITE_URL", minakeep_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    candidates_file.write_text(
        json.dumps(
            [
                {
                    "full_name": "owner/fixture",
                    "repo_url": local_repo.as_uri(),
                    "rank": 1,
                },
            ]
        ),
        encoding="utf-8",
    )

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--candidates-file",
                str(candidates_file),
            ],
        )
        assert trigger_result.exit_code == 2
        assert (
            _compact_output(
                "Minakeep publication failed after 3 attempt(s): fixture publication failure 3"
            )
            in _compact_output(trigger_result.stdout)
        )

        settings = load_settings(config_path)
        store = SqliteStore(settings.database_path)
        runs = store.list_runs(limit=5)
        repository = store.get_repository("owner/fixture")
        status_result = runner.invoke(app, ["status", "--config", str(config_path)])

        assert status_result.exit_code == 0
        assert "failed" in status_result.stdout
        assert "minakeep-publication" in status_result.stdout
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
        assert len(_read_minakeep_fixture_requests(minakeep_fixture_path)) == 3
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_trigger_without_candidates_file_reaches_editorial_retention_from_mock_trending(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    artifacts_dir = tmp_path / "artifacts"
    workspace_root = tmp_path / "workspaces"
    local_repo = _create_local_git_repository(tmp_path, name="owner-one/project-alpha")
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": (
                    "A fixture repository discovered through a mocked trending page."
                ),
                "project_type": "fixture repository",
                "key_capabilities": [
                    "can be selected from mocked trending markup",
                    "retains validated editorial artifacts after inspection",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository provides static README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The fixture is intentionally small and exists to exercise "
                        "the deterministic CLI flow."
                    )
                ],
            },
            {
                "title": "Mock Trending Trigger Produces Retained Editorial Artifacts",
                "markdown_body": _build_valid_markdown_body(local_repo.as_uri()),
            },
        ],
    )
    trending_path = _write_mock_trending_page(tmp_path, local_repo.as_uri())
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    _set_trending_url(config_path, trending_path.as_uri())

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--dry-run",
            ],
        )
        assert trigger_result.exit_code == 0
        assert "retained editorial artifacts for owner-one/project-alpha" in trigger_result.stdout

        history_result = runner.invoke(app, ["history", "--config", str(config_path)])
        assert history_result.exit_code == 0
        assert "Run history" in history_result.stdout

        settings = load_settings(config_path)
        runs = SqliteStore(settings.database_path).list_runs(limit=5)
        assert len(runs) == 1
        assert runs[0].status == "artifact-retained"
        assert runs[0].selected_repo == "owner-one/project-alpha"
        assert runs[0].note_path is not None
        assert Path(runs[0].note_path).is_file()
        assert (artifacts_dir / runs[0].run_id / "editorial-input.json").is_file()
        assert (artifacts_dir / runs[0].run_id / "analysis.json").is_file()
        assert len(_read_llm_fixture_requests(llm_fixture_path)) == 2

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "idle" in status_result.stdout
        assert "artifact-retained" in status_result.stdout
        assert "editorial-artifacts" in status_result.stdout
        assert not any(workspace_root.iterdir())
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_trigger_with_candidates_file_skips_persisted_retry_suppressed_repository(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    candidates_file = tmp_path / "candidates.json"
    bravo_repo = _create_local_git_repository(tmp_path, name="owner/bravo")
    llm_fixture_path = _write_llm_fixture(
        tmp_path,
        [
            {
                "project_summary": (
                    "A fixture repository selected after retry cooldown suppression."
                ),
                "project_type": "fixture repository",
                "key_capabilities": [
                    "proves persisted retry suppression skips the higher-ranked candidate",
                    "retains editorial artifacts for the selected fallback repository",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The fallback repository still yields README and source evidence.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The fixture is narrow and exists to keep retry-cooldown "
                        "coverage deterministic."
                    )
                ],
            },
            {
                "title": "Retry Suppression Still Reaches Editorial Retention",
                "markdown_body": _build_valid_markdown_body(bravo_repo.as_uri()),
            },
        ],
    )
    _set_env(monkeypatch, tmp_path, config_path, llm_base=llm_fixture_path.as_uri())

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0
    candidates_file.write_text(
        json.dumps(
            [
                {
                    "full_name": "owner/alpha",
                    "repo_url": _create_local_git_repository(tmp_path, name="owner/alpha").as_uri(),
                    "rank": 1,
                },
                {
                    "full_name": "owner/bravo",
                    "repo_url": bravo_repo.as_uri(),
                    "rank": 2,
                },
            ]
        ),
        encoding="utf-8",
    )

    failed_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    settings = load_settings(config_path)
    store = SqliteStore(settings.database_path)
    alpha = TrendingCandidate(
        full_name="owner/alpha",
        repo_url=(tmp_path / "owner" / "alpha").as_uri(),
        rank=1,
    )
    store.upsert_repository_observation(alpha, seen_at=failed_at)
    store.mark_repository_retry_cooldown("owner/alpha", failed_at=failed_at)

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)

        trigger_result = runner.invoke(
            app,
            [
                "trigger",
                "--config",
                str(config_path),
                "--dry-run",
                "--candidates-file",
                str(candidates_file),
            ],
        )
        assert trigger_result.exit_code == 0
        assert "retained editorial artifacts for owner/bravo" in trigger_result.stdout

        history_result = runner.invoke(app, ["history", "--config", str(config_path)])
        assert history_result.exit_code == 0
        assert "Run history" in history_result.stdout
        runs = SqliteStore(load_settings(config_path).database_path).list_runs(limit=5)
        assert len(runs) == 1
        assert runs[0].status == "artifact-retained"
        assert runs[0].selected_repo == "owner/bravo"
        assert len(_read_llm_fixture_requests(llm_fixture_path)) == 2
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        _wait_until(lambda: not pid_file.exists())


@pytest.mark.e2e
def test_restart_replaces_background_daemon_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    try:
        start_result = runner.invoke(app, ["start", "--config", str(config_path)])
        assert start_result.exit_code == 0
        _wait_until(pid_file.exists)
        first_pid = int(pid_file.read_text(encoding="utf-8").strip())

        restart_result = runner.invoke(app, ["restart", "--config", str(config_path)])
        assert restart_result.exit_code == 0
        _wait_until(
            lambda: pid_file.exists()
            and int(pid_file.read_text(encoding="utf-8").strip()) != first_pid
        )

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "idle" in status_result.stdout
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0


@pytest.mark.e2e
def test_foreground_daemon_exposes_status_current_and_stop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "mghtrend",
            "run",
            "--config",
            str(config_path),
        ],
        env=_runtime_env(tmp_path, config_path),
        start_new_session=True,
    )
    try:
        _wait_until(pid_file.exists)

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "Daemon status" in status_result.stdout
        assert "idle" in status_result.stdout

        current_result = runner.invoke(app, ["current", "--config", str(config_path)])
        assert current_result.exit_code == 0
        assert "Current activity" in current_result.stdout
        assert "discovery-selection" in current_result.stdout

        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        assert "Daemon stopped" in stop_result.stdout
        _wait_until(lambda: process.poll() is not None)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            _wait_until(lambda: process.poll() is not None)

    assert process.returncode == 0
    assert not pid_file.exists()


@pytest.mark.e2e
def test_foreground_daemon_with_log_file_exposes_operator_logs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    log_file = tmp_path / "logs" / "daemon.log"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "mghtrend",
            "run",
            "--config",
            str(config_path),
            "--log-file",
            str(log_file),
        ],
        env=_runtime_env(tmp_path, config_path),
        start_new_session=True,
    )
    try:
        _wait_until(pid_file.exists)
        _wait_until(
            lambda: log_file.exists()
            and "Daemon control endpoint ready" in log_file.read_text(encoding="utf-8")
        )

        status_result = runner.invoke(app, ["status", "--config", str(config_path)])
        assert status_result.exit_code == 0
        assert "idle" in status_result.stdout

        logs_result = runner.invoke(app, ["logs", "--config", str(config_path)])
        compact_logs = _compact_output(logs_result.stdout)
        assert logs_result.exit_code == 0
        assert str(log_file) in compact_logs
        assert "Daemon control endpoint ready" in logs_result.stdout

        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
        assert "Daemon stopped" in stop_result.stdout
        _wait_until(lambda: process.poll() is not None)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            _wait_until(lambda: process.poll() is not None)

    assert process.returncode == 0
    assert not pid_file.exists()


@pytest.mark.e2e
def test_force_stop_clears_runtime_state_and_runtime_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    runtime_dir = tmp_path / "runtime"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    start_result = runner.invoke(app, ["start", "--config", str(config_path)])
    assert start_result.exit_code == 0
    _wait_until(pid_file.exists)

    stop_result = runner.invoke(app, ["stop", "--force", "--config", str(config_path)])
    assert stop_result.exit_code == 0
    assert "Force-stopped daemon PID" in stop_result.stdout

    status_result = runner.invoke(app, ["status", "--config", str(config_path)])
    assert status_result.exit_code == 0
    assert "stopped" in status_result.stdout
    assert "Force stop issued from CLI." in status_result.stdout
    assert not pid_file.exists()
    assert not any(runtime_dir.glob("*.sock"))


@pytest.mark.e2e
def test_forced_kill_recovery_reconciles_runtime_and_repairs_fresh_workspace_on_restart(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config" / "mghtrend.toml"
    heartbeat_file = tmp_path / "runtime" / "mghtrend.heartbeat"
    pid_file = tmp_path / "runtime" / "mghtrend.pid"
    runtime_dir = tmp_path / "runtime"
    workspace_root = tmp_path / "workspaces"
    _set_env(monkeypatch, tmp_path, config_path)

    init_result = runner.invoke(app, ["init", "--config", str(config_path)])
    assert init_result.exit_code == 0

    start_result = runner.invoke(app, ["start", "--config", str(config_path)])
    assert start_result.exit_code == 0
    _wait_until(pid_file.exists)
    first_pid = int(pid_file.read_text(encoding="utf-8").strip())

    leftover_workspace = workspace_root / "stale-run"
    leftover_workspace.mkdir(parents=True)
    (leftover_workspace / MANAGED_WORKSPACE_MARKER).write_text("managed\n", encoding="utf-8")
    (leftover_workspace / "repo").mkdir()

    os.kill(first_pid, signal.SIGKILL)
    _wait_until(lambda: not _heartbeat_fresh(heartbeat_file))

    status_result = runner.invoke(app, ["status", "--config", str(config_path)])
    assert status_result.exit_code == 0
    assert "stopped" in status_result.stdout
    assert "Recovered stale runtime state" in status_result.stdout
    assert not pid_file.exists()
    assert not any(runtime_dir.glob("*.sock"))

    current_result = runner.invoke(app, ["current", "--config", str(config_path)])
    assert current_result.exit_code == 0
    assert "Current activity" in current_result.stdout
    assert "stopped" in current_result.stdout

    restart_result = runner.invoke(app, ["start", "--config", str(config_path)])
    assert restart_result.exit_code == 0
    _wait_until(
        lambda: pid_file.exists()
        and int(pid_file.read_text(encoding="utf-8").strip()) != first_pid
    )
    _wait_until(lambda: not leftover_workspace.exists())

    try:
        recovered_status = runner.invoke(app, ["status", "--config", str(config_path)])
        assert recovered_status.exit_code == 0
        assert "idle" in recovered_status.stdout
    finally:
        stop_result = runner.invoke(app, ["stop", "--config", str(config_path)])
        assert stop_result.exit_code == 0
