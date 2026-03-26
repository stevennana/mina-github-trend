from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from mghtrend.config import Settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.workspace import (
    CloneMetadata,
    StaticRepositoryEvidence,
    WorkspaceInspectionResult,
    build_tree_summary,
    find_readme,
    read_text_evidence,
    select_manifest_paths,
    select_source_paths,
)

MANAGED_WORKSPACE_MARKER = ".mghtrend-workspace"


def managed_workspace_marker_path(workspace_path: Path) -> Path:
    return workspace_path / MANAGED_WORKSPACE_MARKER


def is_managed_workspace(root: Path, workspace_path: Path) -> bool:
    if workspace_path.is_symlink() or not workspace_path.is_dir():
        return False
    target = workspace_path.resolve()
    if target == root or not target.is_relative_to(root):
        return False
    marker = managed_workspace_marker_path(target)
    return marker.exists() and marker.is_file() and not marker.is_symlink()


class WorkspaceInspectionService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def inspect_candidate(
        self,
        candidate: TrendingCandidate,
        *,
        run_id: str,
    ) -> WorkspaceInspectionResult:
        workspace_path = self.create_run_workspace(run_id)
        repository_path = workspace_path / "repo"
        try:
            clone = self.clone_repository(candidate.repo_url, repository_path)
            evidence = self.inspect_repository(repository_path)
            return WorkspaceInspectionResult(
                run_id=run_id,
                workspace_path=str(workspace_path),
                repository_path=str(repository_path),
                evidence=evidence,
                clone=clone,
            )
        finally:
            self.cleanup_workspace(workspace_path)

    def create_run_workspace(self, run_id: str) -> Path:
        self.settings.service.workspace_root.mkdir(parents=True, exist_ok=True)
        workspace_path = self.settings.service.workspace_root / run_id
        root = self.settings.service.workspace_root.resolve()
        target = workspace_path.resolve(strict=False)
        if target == root or not target.is_relative_to(root):
            raise ValueError(f"Run id escapes workspace root: {run_id}")
        workspace_path.mkdir(parents=True, exist_ok=False)
        try:
            managed_workspace_marker_path(workspace_path).write_text("managed\n", encoding="utf-8")
        except Exception:
            shutil.rmtree(workspace_path, ignore_errors=True)
            raise
        return workspace_path

    def cleanup_workspace(self, workspace_path: Path) -> None:
        if not workspace_path.exists():
            return
        root = self.settings.service.workspace_root.resolve()
        target = workspace_path.resolve()
        if target == root or not target.is_relative_to(root):
            raise ValueError(f"Refusing to remove unmanaged workspace path: {workspace_path}")
        shutil.rmtree(target)

    def clone_repository(self, repo_url: str, destination: Path) -> CloneMetadata:
        started = time.monotonic()
        command = [
            "git",
            "-c",
            "protocol.file.allow=always",
            "clone",
            "--depth",
            "1",
            "--quiet",
            repo_url,
            str(destination),
        ]
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        duration_ms = int((time.monotonic() - started) * 1000)
        if result.returncode == 0:
            return CloneMetadata(outcome="success", duration_ms=duration_ms)
        detail = result.stderr.strip() or result.stdout.strip() or "unknown git clone error"
        raise RuntimeError(f"git clone failed for {repo_url} after {duration_ms}ms: {detail}")

    def inspect_repository(self, repository_path: Path) -> StaticRepositoryEvidence:
        max_file_bytes = self.settings.analysis.max_file_bytes
        readme_path = find_readme(repository_path)
        readme = (
            read_text_evidence(
                readme_path,
                max_file_bytes=max_file_bytes,
                relative_to=repository_path,
            )
            if readme_path is not None
            else None
        )
        manifests = tuple(
            read_text_evidence(
                path,
                max_file_bytes=max_file_bytes,
                relative_to=repository_path,
            )
            for path in select_manifest_paths(repository_path)
        )
        tree_summary = build_tree_summary(repository_path, limit=self.settings.analysis.max_files)
        source_files = tuple(
            read_text_evidence(
                path,
                max_file_bytes=max_file_bytes,
                relative_to=repository_path,
            )
            for path in select_source_paths(repository_path)
        )
        return StaticRepositoryEvidence(
            readme=readme,
            manifests=manifests,
            tree_summary=tree_summary,
            source_files=source_files,
        )


def is_local_repo_url(repo_url: str) -> bool:
    parsed = urlparse(repo_url)
    if parsed.scheme == "file":
        return True
    if parsed.scheme:
        return False
    return Path(repo_url).exists()
