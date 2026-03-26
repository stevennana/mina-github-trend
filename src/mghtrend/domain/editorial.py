from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from mghtrend.domain.workspace import StaticRepositoryEvidence


@dataclass(slots=True)
class EditorialPromptInput:
    run_id: str
    generated_at: str
    repository_full_name: str
    repository_url: str
    repository_rank: int
    post_language: str
    evidence: StaticRepositoryEvidence

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "generated_at": self.generated_at,
            "repository_full_name": self.repository_full_name,
            "repository_url": self.repository_url,
            "repository_rank": self.repository_rank,
            "post_language": self.post_language,
            "evidence": self.evidence.to_dict(),
        }


@dataclass(slots=True)
class EvidenceHighlight:
    claim: str
    evidence_paths: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim": self.claim,
            "evidence_paths": list(self.evidence_paths),
        }


@dataclass(slots=True)
class StructuredEditorialAnalysis:
    project_summary: str
    project_type: str
    key_capabilities: tuple[str, ...]
    evidence_highlights: tuple[EvidenceHighlight, ...]
    risks_or_unknowns: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_summary": self.project_summary,
            "project_type": self.project_type,
            "key_capabilities": list(self.key_capabilities),
            "evidence_highlights": [
                highlight.to_dict() for highlight in self.evidence_highlights
            ],
            "risks_or_unknowns": list(self.risks_or_unknowns),
        }


@dataclass(slots=True)
class GeneratedEditorialNote:
    title: str
    markdown_body: str
    body_word_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RetainedArtifactPaths:
    artifact_dir: str
    prompt_input_path: str
    analysis_path: str
    note_path: str
    metadata_path: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RetainedEditorialArtifact:
    run_id: str
    repository_full_name: str
    generated_at: str
    dry_run: bool
    llm_requested: bool
    paths: RetainedArtifactPaths
    status: str = "retained"
    failure_stage: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "repository_full_name": self.repository_full_name,
            "generated_at": self.generated_at,
            "dry_run": self.dry_run,
            "llm_requested": self.llm_requested,
            "paths": self.paths.to_dict(),
            "status": self.status,
            "failure_stage": self.failure_stage,
            "error_message": self.error_message,
        }


@dataclass(slots=True)
class EditorialRetentionResult:
    prompt_input: EditorialPromptInput
    analysis: StructuredEditorialAnalysis
    note: GeneratedEditorialNote
    retained_artifact: RetainedEditorialArtifact

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt_input": self.prompt_input.to_dict(),
            "analysis": self.analysis.to_dict(),
            "note": self.note.to_dict(),
            "retained_artifact": self.retained_artifact.to_dict(),
        }
