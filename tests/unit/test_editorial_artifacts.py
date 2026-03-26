from __future__ import annotations

from pathlib import Path

from mghtrend.application.editorial import EditorialArtifactService
from mghtrend.config import load_settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.workspace import (
    CloneMetadata,
    StaticRepositoryEvidence,
    TextEvidence,
    WorkspaceInspectionResult,
)


def test_editorial_artifact_service_writes_foundation_note_and_prompt_input(tmp_path: Path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    settings = load_settings(config_path)
    settings.service.artifacts_dir = tmp_path / "artifacts"
    service = EditorialArtifactService(settings)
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
    metadata_path = Path(retained.retained_artifact.paths.metadata_path)

    assert note_path.is_file()
    assert prompt_input_path.is_file()
    assert metadata_path.is_file()
    assert "owner/example" in note_path.read_text(encoding="utf-8")
    assert "Source repository: https://github.com/owner/example" in note_path.read_text(
        encoding="utf-8"
    )
    assert "README: README.md" in note_path.read_text(encoding="utf-8")
    assert '"post_language": "en"' in prompt_input_path.read_text(encoding="utf-8")
    assert '"llm_requested": false' in metadata_path.read_text(encoding="utf-8")
