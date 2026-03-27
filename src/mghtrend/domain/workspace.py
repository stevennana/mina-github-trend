from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

README_CANDIDATE_NAMES = (
    "README.md",
    "README.rst",
    "README.txt",
    "README",
)
MANIFEST_FILENAMES = frozenset(
    {
        "pyproject.toml",
        "requirements.txt",
        "package.json",
        "Cargo.toml",
        "go.mod",
        "Pipfile",
        "Gemfile",
        "composer.json",
        "pom.xml",
    }
)
SOURCE_FILE_EXTENSIONS = frozenset(
    {
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".go",
        ".rs",
        ".java",
        ".kt",
        ".rb",
        ".php",
        ".c",
        ".h",
        ".cc",
        ".cpp",
        ".cs",
        ".swift",
        ".scala",
        ".sh",
        ".bash",
        ".zsh",
    }
)
SOURCE_PRIORITY_DIRECTORIES = frozenset({"src", "app", "lib", "cmd", "internal", "pkg"})
IGNORED_DIRECTORY_NAMES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "dist",
        "build",
    }
)
SECRET_LIKE_FILENAMES = frozenset(
    {
        ".env",
        ".npmrc",
        ".pypirc",
        "id_rsa",
        "id_dsa",
    }
)
MAX_TREE_SUMMARY_ENTRIES = 40
MAX_MANIFEST_FILES = 8
MAX_SOURCE_FILES = 6


@dataclass(slots=True)
class TextEvidence:
    path: str
    size_bytes: int
    content: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StaticRepositoryEvidence:
    readme: TextEvidence | None = None
    manifests: tuple[TextEvidence, ...] = ()
    tree_summary: tuple[str, ...] = ()
    source_files: tuple[TextEvidence, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "readme": self.readme.to_dict() if self.readme is not None else None,
            "manifests": [manifest.to_dict() for manifest in self.manifests],
            "tree_summary": list(self.tree_summary),
            "source_files": [source.to_dict() for source in self.source_files],
        }


@dataclass(slots=True)
class CloneMetadata:
    outcome: str
    duration_ms: int
    depth: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class WorkspaceInspectionResult:
    run_id: str
    workspace_path: str
    repository_path: str
    evidence: StaticRepositoryEvidence
    clone: CloneMetadata | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "workspace_path": self.workspace_path,
            "repository_path": self.repository_path,
            "evidence": self.evidence.to_dict(),
            "clone": self.clone.to_dict() if self.clone is not None else None,
        }


def _is_secret_like(path: Path) -> bool:
    name = path.name
    if name in SECRET_LIKE_FILENAMES:
        return True
    return name.startswith(".env.")


def _decode_text(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")


def _is_binary_file(path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    with path.open("rb") as handle:
        return b"\0" in handle.read(1024)


def read_text_evidence(
    path: Path,
    *,
    max_file_bytes: int,
    relative_to: Path | None = None,
) -> TextEvidence:
    if path.is_symlink():
        raise ValueError(f"Refusing to read symlinked file as text: {path}")
    raw = path.read_bytes()
    if b"\0" in raw:
        raise ValueError(f"Refusing to read binary file as text: {path}")
    clipped = raw[:max_file_bytes]
    display_path = (
        path.relative_to(relative_to).as_posix() if relative_to is not None else path.name
    )
    return TextEvidence(
        path=display_path,
        size_bytes=len(raw),
        content=_decode_text(clipped),
    )


def find_readme(repo_path: Path) -> Path | None:
    children = {
        child.name.lower(): child
        for child in repo_path.iterdir()
        if child.is_file() and not child.is_symlink() and not _is_binary_file(child)
    }
    for candidate in README_CANDIDATE_NAMES:
        readme = children.get(candidate.lower())
        if readme is not None:
            return readme
    return None


def select_manifest_paths(repo_path: Path) -> tuple[Path, ...]:
    manifests: list[Path] = []
    for path in iter_repository_files(repo_path):
        if path.name not in MANIFEST_FILENAMES:
            continue
        manifests.append(path)
        if len(manifests) >= MAX_MANIFEST_FILES:
            break
    return tuple(manifests)


def _source_priority(path: Path) -> tuple[int, int, str]:
    return (
        0 if any(part in SOURCE_PRIORITY_DIRECTORIES for part in path.parts[:-1]) else 1,
        len(path.parts),
        path.as_posix(),
    )


def select_source_paths(repo_path: Path, *, limit: int = MAX_SOURCE_FILES) -> tuple[Path, ...]:
    source_files: list[Path] = []
    for path in iter_repository_files(repo_path):
        relative = path.relative_to(repo_path)
        if path.name in MANIFEST_FILENAMES:
            continue
        if relative.name.lower() in {candidate.lower() for candidate in README_CANDIDATE_NAMES}:
            continue
        if path.suffix.lower() not in SOURCE_FILE_EXTENSIONS:
            continue
        source_files.append(path)
    source_files.sort(key=lambda candidate: _source_priority(candidate.relative_to(repo_path)))
    return tuple(source_files[:limit])


def iter_repository_files(repo_path: Path) -> tuple[Path, ...]:
    files: list[Path] = []
    for root, dirnames, filenames in os.walk(repo_path, topdown=True, followlinks=False):
        current_root = Path(root)
        dirnames[:] = [
            name
            for name in sorted(dirnames)
            if name not in IGNORED_DIRECTORY_NAMES and not (current_root / name).is_symlink()
        ]
        for filename in sorted(filenames):
            candidate = current_root / filename
            relative = candidate.relative_to(repo_path)
            if candidate.is_symlink():
                continue
            if any(part in IGNORED_DIRECTORY_NAMES for part in relative.parts[:-1]):
                continue
            if _is_secret_like(relative):
                continue
            if _is_binary_file(candidate):
                continue
            files.append(candidate)
    return tuple(files)


def build_tree_summary(
    repo_path: Path,
    *,
    limit: int = MAX_TREE_SUMMARY_ENTRIES,
) -> tuple[str, ...]:
    entries: list[str] = []
    for path in iter_repository_files(repo_path):
        entries.append(path.relative_to(repo_path).as_posix())
        if len(entries) >= limit:
            break
    return tuple(entries)
