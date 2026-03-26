from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from mghtrend.application.editorial import EditorialArtifactService
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.workspace import (
    CloneMetadata,
    StaticRepositoryEvidence,
    TextEvidence,
    WorkspaceInspectionResult,
)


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


class FakeLlmClient:
    def __init__(self) -> None:
        self.requests: list[dict[str, str]] = []

    def request_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        self.requests.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
            }
        )
        if len(self.requests) == 1:
            return {
                "project_summary": (
                    "A static Python CLI for turning trending repositories into notes."
                ),
                "project_type": "operator-facing CLI daemon",
                "key_capabilities": [
                    "collects repository evidence without executing project code",
                    "retains operator-auditable artifacts for each run",
                ],
                "evidence_highlights": [
                    {
                        "claim": "The repository is centered on CLI execution.",
                        "evidence_paths": ["README.md", "src/main.py"],
                    }
                ],
                "risks_or_unknowns": [
                    (
                        "The retained evidence does not prove runtime behavior beyond the "
                        "inspected files."
                    )
                ],
            }
        return {
            "title": "Fixture Repo Turns Trending Evidence Into Operator Notes",
            "markdown_body": _build_valid_markdown_body("https://github.com/owner/example"),
        }


class InvalidNoteLlmClient(FakeLlmClient):
    def request_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        response = super().request_json(system_prompt=system_prompt, user_prompt=user_prompt)
        if len(self.requests) == 2:
            return {
                "title": "Fixture Repo Produces Invalid Editorial Output",
                "markdown_body": (
                    "Source repository: [owner/fixture](https://github.com/owner/example)\n\n"
                    "## What It Does\n\nToo short.\n\n"
                    "## Evidence\n\nStill too short.\n\n"
                    "## Why It Matters\n\nMissing the disclaimer on purpose.\n"
                ),
            }
        return response


def test_editorial_artifact_service_runs_structured_analysis_before_note_generation(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    settings = load_settings(config_path)
    settings.service.artifacts_dir = tmp_path / "artifacts"
    llm_client = FakeLlmClient()
    service = EditorialArtifactService(settings, llm_client=llm_client)
    candidate = TrendingCandidate(
        full_name="owner/example",
        repo_url="https://github.com/owner/example",
        rank=3,
    )
    inspection = WorkspaceInspectionResult(
        run_id="manual-test",
        workspace_path=str(tmp_path / "workspaces" / "manual-test"),
        repository_path=str(tmp_path / "workspaces" / "manual-test" / "repo"),
        evidence=StaticRepositoryEvidence(
            readme=TextEvidence(
                path="README.md",
                size_bytes=10,
                content="# Example\n",
            ),
            manifests=(
                TextEvidence(
                    path="pyproject.toml",
                    size_bytes=18,
                    content="[project]\nname='x'\n",
                ),
            ),
            tree_summary=("README.md", "pyproject.toml", "src/main.py"),
            source_files=(
                TextEvidence(
                    path="src/main.py",
                    size_bytes=14,
                    content="print('x')\n",
                ),
            ),
        ),
        clone=CloneMetadata(outcome="success", duration_ms=5),
    )

    retained = service.retain_artifacts(
        candidate,
        inspection,
        dry_run=True,
        generated_at="2026-03-27T00:00:00+00:00",
    )

    note_path = Path(retained.retained_artifact.paths.note_path)
    prompt_input_path = Path(retained.retained_artifact.paths.prompt_input_path)
    analysis_path = Path(retained.retained_artifact.paths.analysis_path)
    metadata_path = Path(retained.retained_artifact.paths.metadata_path)

    assert len(llm_client.requests) == 2
    first_payload = json.loads(llm_client.requests[0]["user_prompt"])
    second_payload = json.loads(llm_client.requests[1]["user_prompt"])

    assert note_path.is_file()
    assert prompt_input_path.is_file()
    assert analysis_path.is_file()
    assert metadata_path.is_file()
    assert retained.retained_artifact.llm_requested is True
    assert retained.note.body_word_count >= 600
    assert first_payload["task"] == "analyze_repository_evidence"
    assert first_payload["structured_evidence"]["readme"]["path"] == "README.md"
    assert second_payload["task"] == "draft_repository_note"
    assert "structured_analysis" in second_payload
    assert "structured_evidence" not in second_payload
    assert "Fixture Repo Turns Trending Evidence Into Operator Notes" in note_path.read_text(
        encoding="utf-8"
    )
    assert '"project_type": "operator-facing CLI daemon"' in analysis_path.read_text(
        encoding="utf-8"
    )
    assert '"llm_requested": true' in metadata_path.read_text(encoding="utf-8")


def test_editorial_artifact_service_retains_failure_metadata_for_invalid_note_output(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    settings = load_settings(config_path)
    settings.service.artifacts_dir = tmp_path / "artifacts"
    service = EditorialArtifactService(settings, llm_client=InvalidNoteLlmClient())
    candidate = TrendingCandidate(
        full_name="owner/example",
        repo_url="https://github.com/owner/example",
        rank=3,
    )
    inspection = WorkspaceInspectionResult(
        run_id="manual-test",
        workspace_path=str(tmp_path / "workspaces" / "manual-test"),
        repository_path=str(tmp_path / "workspaces" / "manual-test" / "repo"),
        evidence=StaticRepositoryEvidence(
            readme=TextEvidence(
                path="README.md",
                size_bytes=10,
                content="# Example\n",
            ),
            manifests=(
                TextEvidence(
                    path="pyproject.toml",
                    size_bytes=18,
                    content="[project]\nname='x'\n",
                ),
            ),
            tree_summary=("README.md", "pyproject.toml", "src/main.py"),
            source_files=(
                TextEvidence(
                    path="src/main.py",
                    size_bytes=14,
                    content="print('x')\n",
                ),
            ),
        ),
        clone=CloneMetadata(outcome="success", duration_ms=5),
    )

    with pytest.raises(ValueError, match="AI disclaimer"):
        service.retain_artifacts(
            candidate,
            inspection,
            dry_run=True,
            generated_at="2026-03-27T00:00:00+00:00",
        )

    artifact_dir = settings.service.artifacts_dir / inspection.run_id
    prompt_input_path = artifact_dir / "editorial-input.json"
    analysis_path = artifact_dir / "analysis.json"
    note_path = artifact_dir / "note.md"
    metadata_path = artifact_dir / "retained-artifact.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    assert prompt_input_path.is_file()
    assert analysis_path.is_file()
    assert not note_path.exists()
    assert metadata_path.is_file()
    assert metadata["status"] == "failed"
    assert metadata["failure_stage"] == "note-generation"
    assert metadata["llm_requested"] is True
    assert metadata["error_message"] == "Generated note body must include an AI disclaimer."
    assert metadata["paths"]["analysis_path"] == str(analysis_path)
