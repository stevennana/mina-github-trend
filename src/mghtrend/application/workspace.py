from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from mghtrend.config import Settings
from mghtrend.domain.discovery import TrendingCandidate
from mghtrend.domain.workspace import (
    StaticRepositoryEvidence,
    WorkspaceInspectionResult,
    build_tree_summary,
    find_readme,
    read_text_evidence,
    select_manifest_paths,
)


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
            self.clone_repository(candidate.repo_url, repository_path)
            evidence = self.inspect_repository(repository_path)
            return WorkspaceInspectionResult(
                run_id=run_id,
                workspace_path=str(workspace_path),
                repository_path=str(repository_path),
                evidence=evidence,
            )
        finally:
            self.cleanup_workspace(workspace_path)

    def create_run_workspace(self, run_id: str) -> Path:
        self.settings.service.workspace_root.mkdir(parents=True, exist_ok=True)
        workspace_path = self.settings.service.workspace_root / run_id
        workspace_path.mkdir(parents=True, exist_ok=False)
        return workspace_path

    def cleanup_workspace(self, workspace_path: Path) -> None:
        if not workspace_path.exists():
            return
        root = self.settings.service.workspace_root.resolve()
        target = workspace_path.resolve()
        if target == root or not target.is_relative_to(root):
            raise ValueError(f"Refusing to remove unmanaged workspace path: {workspace_path}")
        shutil.rmtree(target)

    def clone_repository(self, repo_url: str, destination: Path) -> None:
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
        if result.returncode == 0:
            return
        detail = result.stderr.strip() or result.stdout.strip() or "unknown git clone error"
        raise RuntimeError(f"git clone failed for {repo_url}: {detail}")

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
        return StaticRepositoryEvidence(
            readme=readme,
            manifests=manifests,
            tree_summary=tree_summary,
        )


def is_local_repo_url(repo_url: str) -> bool:
    parsed = urlparse(repo_url)
    if parsed.scheme == "file":
        return True
    if parsed.scheme:
        return False
    return Path(repo_url).exists()
