from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Protocol, cast

from mghtrend.config import Settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.editorial import (
    EditorialPromptInput,
    EditorialRetentionResult,
    EvidenceHighlight,
    GeneratedEditorialNote,
    RetainedArtifactPaths,
    RetainedEditorialArtifact,
    StructuredEditorialAnalysis,
)
from mghtrend.domain.workspace import WorkspaceInspectionResult
from mghtrend.infrastructure.openai_compatible import OpenAiCompatibleClient

_WORD_RE = re.compile(r"\b[\w'-]+\b")
_MIN_BODY_WORDS = 600
_MAX_BODY_WORDS = 1200


class JsonLlmClient(Protocol):
    def request_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> object: ...


def _dump_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _normalize_text(value: Any, *, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty.")
    return cleaned


def _normalize_string_list(
    value: Any,
    *,
    field_name: str,
    minimum: int = 1,
) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a JSON array.")
    cleaned = tuple(
        item.strip()
        for item in value
        if isinstance(item, str) and item.strip()
    )
    if len(cleaned) < minimum:
        raise ValueError(f"{field_name} must contain at least {minimum} item(s).")
    return cleaned


def _build_analysis_payload(prompt_input: EditorialPromptInput) -> dict[str, Any]:
    evidence = prompt_input.evidence
    return {
        "task": "analyze_repository_evidence",
        "repository": {
            "full_name": prompt_input.repository_full_name,
            "url": prompt_input.repository_url,
            "trending_rank": prompt_input.repository_rank,
            "post_language": prompt_input.post_language,
        },
        "structured_evidence": {
            "readme": evidence.readme.to_dict() if evidence.readme is not None else None,
            "manifests": [manifest.to_dict() for manifest in evidence.manifests],
            "source_files": [source.to_dict() for source in evidence.source_files],
            "tree_summary": list(evidence.tree_summary),
            "evidence_counts": {
                "manifest_files": len(evidence.manifests),
                "source_files": len(evidence.source_files),
                "tree_entries": len(evidence.tree_summary),
            },
        },
        "required_response_shape": {
            "project_summary": "string",
            "project_type": "string",
            "key_capabilities": ["string"],
            "evidence_highlights": [
                {
                    "claim": "string",
                    "evidence_paths": ["string"],
                }
            ],
            "risks_or_unknowns": ["string"],
        },
    }


def _build_note_payload(
    candidate: TrendingCandidate,
    prompt_input: EditorialPromptInput,
    analysis: StructuredEditorialAnalysis,
) -> dict[str, Any]:
    return {
        "task": "draft_repository_note",
        "repository": {
            "full_name": candidate.full_name,
            "url": candidate.repo_url,
            "trending_rank": candidate.rank,
            "language": prompt_input.post_language,
        },
        "structured_analysis": analysis.to_dict(),
        "requirements": {
            "title": "Return a concise Markdown-ready title without a leading #.",
            "markdown_body": (
                "Return a 600-1200 word Markdown body in English with an AI disclaimer, "
                "a source link to the repository URL, and clear section headings."
            ),
            "required_sections": [
                "## What It Does",
                "## Evidence",
                "## Why It Matters",
            ],
            "required_markers": [
                "> AI disclaimer:",
                candidate.repo_url,
            ],
        },
        "required_response_shape": {
            "title": "string",
            "markdown_body": "string",
        },
    }


def _analysis_system_prompt(post_language: str) -> str:
    return (
        "You analyze static repository evidence and return JSON only. "
        "Stay conservative, evidence-based, and avoid speculative claims. "
        f"Use {post_language} phrasing for any prose values."
    )


def _note_system_prompt(post_language: str) -> str:
    return (
        "You write an evidence-based repository note and return JSON only. "
        "Use the provided structured analysis instead of raw repository dumps. "
        f"Write the markdown body in {post_language}."
    )


def _coerce_payload(response: object) -> dict[str, Any]:
    if isinstance(response, dict):
        payload = response
    else:
        payload = cast(Any, response).payload
    if not isinstance(payload, dict):
        raise ValueError("LLM client response payload must be a JSON object.")
    return payload


def _parse_analysis(payload: dict[str, Any]) -> StructuredEditorialAnalysis:
    raw_highlights = payload.get("evidence_highlights")
    if not isinstance(raw_highlights, list) or not raw_highlights:
        raise ValueError("evidence_highlights must contain at least one item.")

    highlights: list[EvidenceHighlight] = []
    for index, item in enumerate(raw_highlights, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"evidence_highlights[{index}] must be an object.")
        claim = _normalize_text(item.get("claim"), field_name=f"evidence_highlights[{index}].claim")
        evidence_paths = _normalize_string_list(
            item.get("evidence_paths"),
            field_name=f"evidence_highlights[{index}].evidence_paths",
        )
        highlights.append(EvidenceHighlight(claim=claim, evidence_paths=evidence_paths))

    return StructuredEditorialAnalysis(
        project_summary=_normalize_text(
            payload.get("project_summary"),
            field_name="project_summary",
        ),
        project_type=_normalize_text(
            payload.get("project_type"),
            field_name="project_type",
        ),
        key_capabilities=_normalize_string_list(
            payload.get("key_capabilities"),
            field_name="key_capabilities",
        ),
        evidence_highlights=tuple(highlights),
        risks_or_unknowns=_normalize_string_list(
            payload.get("risks_or_unknowns"),
            field_name="risks_or_unknowns",
        ),
    )


def _count_words(value: str) -> int:
    return len(_WORD_RE.findall(value))


def _validate_note_body(body: str, *, repo_url: str) -> int:
    if "AI disclaimer" not in body:
        raise ValueError("Generated note body must include an AI disclaimer.")
    if repo_url not in body:
        raise ValueError("Generated note body must include the source repository link.")
    for heading in ("## What It Does", "## Evidence", "## Why It Matters"):
        if heading not in body:
            raise ValueError(f"Generated note body must include the heading: {heading}")
    word_count = _count_words(body)
    if word_count < _MIN_BODY_WORDS or word_count > _MAX_BODY_WORDS:
        raise ValueError(
            "Generated note body must contain between "
            f"{_MIN_BODY_WORDS} and {_MAX_BODY_WORDS} words; got {word_count}."
        )
    return word_count


def _parse_note(payload: dict[str, Any], *, repo_url: str) -> GeneratedEditorialNote:
    title = _normalize_text(payload.get("title"), field_name="title")
    if title.startswith("#"):
        raise ValueError("title must not include a leading Markdown heading marker.")
    markdown_body = _normalize_text(payload.get("markdown_body"), field_name="markdown_body")
    return GeneratedEditorialNote(
        title=title,
        markdown_body=markdown_body,
        body_word_count=_validate_note_body(markdown_body, repo_url=repo_url),
    )


def _render_note(note: GeneratedEditorialNote) -> str:
    return f"# {note.title}\n\n{note.markdown_body.rstrip()}\n"


def _retained_paths(artifact_dir: Path) -> RetainedArtifactPaths:
    return RetainedArtifactPaths(
        artifact_dir=str(artifact_dir),
        prompt_input_path=str(artifact_dir / "editorial-input.json"),
        analysis_path=str(artifact_dir / "analysis.json"),
        note_path=str(artifact_dir / "note.md"),
        metadata_path=str(artifact_dir / "retained-artifact.json"),
    )


class EditorialArtifactService:
    def __init__(
        self,
        settings: Settings,
        *,
        llm_client: JsonLlmClient | None = None,
    ) -> None:
        self.settings = settings
        self.llm_client = llm_client or OpenAiCompatibleClient(settings)

    def retain_artifacts(
        self,
        candidate: TrendingCandidate,
        inspection: WorkspaceInspectionResult,
        *,
        dry_run: bool,
        generated_at: str,
    ) -> EditorialRetentionResult:
        artifact_dir = self.settings.service.artifacts_dir / inspection.run_id
        artifact_dir.mkdir(parents=True, exist_ok=True)
        paths = _retained_paths(artifact_dir)

        prompt_input = EditorialPromptInput(
            run_id=inspection.run_id,
            generated_at=generated_at,
            repository_full_name=candidate.full_name,
            repository_url=candidate.repo_url,
            repository_rank=candidate.rank,
            post_language=self.settings.analysis.post_language,
            evidence=inspection.evidence,
        )
        analysis: StructuredEditorialAnalysis | None = None
        note: GeneratedEditorialNote | None = None
        llm_requested = False
        stage = "prompt-input"

        _dump_json(Path(paths.prompt_input_path), prompt_input.to_dict())

        try:
            stage = "analysis"
            analysis_payload = _build_analysis_payload(prompt_input)
            raw_analysis = self.llm_client.request_json(
                system_prompt=_analysis_system_prompt(prompt_input.post_language),
                user_prompt=json.dumps(analysis_payload, indent=2, ensure_ascii=False),
            )
            llm_requested = True
            analysis = _parse_analysis(_coerce_payload(raw_analysis))
            _dump_json(Path(paths.analysis_path), analysis.to_dict())

            stage = "note-generation"
            note_payload = _build_note_payload(candidate, prompt_input, analysis)
            raw_note = self.llm_client.request_json(
                system_prompt=_note_system_prompt(prompt_input.post_language),
                user_prompt=json.dumps(note_payload, indent=2, ensure_ascii=False),
            )
            note = _parse_note(_coerce_payload(raw_note), repo_url=candidate.repo_url)
            Path(paths.note_path).write_text(_render_note(note), encoding="utf-8")
        except Exception as exc:
            failure_artifact = RetainedEditorialArtifact(
                run_id=inspection.run_id,
                repository_full_name=candidate.full_name,
                generated_at=generated_at,
                dry_run=dry_run,
                llm_requested=llm_requested,
                paths=paths,
                status="failed",
                failure_stage=stage,
                error_message=str(exc),
            )
            _dump_json(Path(paths.metadata_path), failure_artifact.to_dict())
            raise

        assert analysis is not None
        assert note is not None
        retained_artifact = RetainedEditorialArtifact(
            run_id=inspection.run_id,
            repository_full_name=candidate.full_name,
            generated_at=generated_at,
            dry_run=dry_run,
            llm_requested=True,
            paths=paths,
        )
        _dump_json(Path(paths.metadata_path), retained_artifact.to_dict())
        return EditorialRetentionResult(
            prompt_input=prompt_input,
            analysis=analysis,
            note=note,
            retained_artifact=retained_artifact,
        )
