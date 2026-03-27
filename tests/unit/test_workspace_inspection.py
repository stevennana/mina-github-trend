from __future__ import annotations

from pathlib import Path

import pytest

from mghtrend.application.workspace import (
    MANAGED_WORKSPACE_MARKER,
    WorkspaceInspectionService,
)
from mghtrend.config import load_settings
from mghtrend.domain.workspace import (
    build_tree_summary,
    find_readme,
    select_manifest_paths,
    select_source_paths,
)


def test_workspace_domain_selects_readme_manifests_and_tree_summary_without_secrets(
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "README.md").write_text("# Demo\n", encoding="utf-8")
    (repo_path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
    (repo_path / "src").mkdir()
    (repo_path / "src" / "main.py").write_text("print('demo')\n", encoding="utf-8")
    (repo_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (repo_path / "node_modules").mkdir()
    (repo_path / "node_modules" / "ignored.js").write_text("console.log('x')\n", encoding="utf-8")

    readme = find_readme(repo_path)
    manifests = select_manifest_paths(repo_path)
    source_files = select_source_paths(repo_path)
    tree_summary = build_tree_summary(repo_path)

    assert readme is not None
    assert readme.name == "README.md"
    assert [path.name for path in manifests] == ["pyproject.toml"]
    expected_source = (repo_path / "src" / "main.py").as_posix()
    assert [path.as_posix() for path in source_files] == [expected_source]
    assert "README.md" in tree_summary
    assert "pyproject.toml" in tree_summary
    assert "src/main.py" in tree_summary
    assert ".env" not in tree_summary
    assert "node_modules/ignored.js" not in tree_summary


def test_workspace_cleanup_refuses_to_remove_paths_outside_workspace_root(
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
    unmanaged = tmp_path / "outside"
    unmanaged.mkdir()

    with pytest.raises(ValueError, match="Refusing to remove unmanaged workspace path"):
        service.cleanup_workspace(unmanaged)


def test_workspace_cleanup_refuses_to_remove_unmarked_directories_inside_workspace_root(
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
    settings.service.workspace_root.mkdir(parents=True)
    service = WorkspaceInspectionService(settings)
    unmanaged = settings.service.workspace_root / "operator-cache"
    unmanaged.mkdir()

    with pytest.raises(ValueError, match="Refusing to remove unmanaged workspace path"):
        service.cleanup_workspace(unmanaged)


def test_create_run_workspace_marks_managed_directories(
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

    workspace_path = service.create_run_workspace("manual-test")

    assert (workspace_path / MANAGED_WORKSPACE_MARKER).is_file()


def test_create_run_workspace_rejects_run_ids_that_escape_workspace_root(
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

    with pytest.raises(ValueError, match="Run id escapes workspace root"):
        service.create_run_workspace("../outside")


def test_workspace_domain_ignores_symlinked_entries(
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "repo"
    outside_path = tmp_path / "outside"
    repo_path.mkdir()
    outside_path.mkdir()
    (outside_path / "README.md").write_text("# Outside\n", encoding="utf-8")
    (outside_path / "pyproject.toml").write_text("[project]\nname='outside'\n", encoding="utf-8")
    (outside_path / "leaked.py").write_text("print('outside')\n", encoding="utf-8")
    (repo_path / "README.md").symlink_to(outside_path / "README.md")
    (repo_path / "pyproject.toml").symlink_to(outside_path / "pyproject.toml")
    (repo_path / "linked.py").symlink_to(outside_path / "leaked.py")

    readme = find_readme(repo_path)
    manifests = select_manifest_paths(repo_path)
    source_files = select_source_paths(repo_path)
    tree_summary = build_tree_summary(repo_path)

    assert readme is None
    assert manifests == ()
    assert source_files == ()
    assert tree_summary == ()


def test_workspace_domain_skips_binary_files_in_evidence_selection(
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "README.md").write_bytes(b"\0binary readme")
    (repo_path / "pyproject.toml").write_bytes(b"[project]\0")
    (repo_path / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (repo_path / "src").mkdir()
    (repo_path / "src" / "main.py").write_bytes(b"print('demo')\0")
    (repo_path / "src" / "helper.ts").write_text("export const demo = 1;\n", encoding="utf-8")

    readme = find_readme(repo_path)
    manifests = select_manifest_paths(repo_path)
    source_files = select_source_paths(repo_path)
    tree_summary = build_tree_summary(repo_path)

    assert readme is None
    assert manifests == ()
    assert [path.relative_to(repo_path).as_posix() for path in source_files] == ["src/helper.ts"]
    assert tree_summary == ("LICENSE", "src/helper.ts")
