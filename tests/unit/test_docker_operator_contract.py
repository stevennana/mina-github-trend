from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read_repo_file(relative_path: str) -> str:
    return (REPO_ROOT / relative_path).read_text(encoding="utf-8")


def test_dockerfile_uses_locked_dependencies_and_exposes_cli_entrypoint() -> None:
    content = _read_repo_file("Dockerfile")

    assert 'COPY pyproject.toml uv.lock README.md ./' in content
    assert "RUN uv sync --frozen --no-dev" in content
    assert 'ENTRYPOINT ["uv", "run", "mghtrend"]' in content
    assert 'CMD ["run"]' in content
    for volume in (
        '"/app/data"',
        '"/app/logs"',
        '"/app/runtime"',
        '"/app/artifacts"',
        '"/app/workspaces"',
    ):
        assert volume in content


def test_compose_defaults_to_foreground_daemon_with_persistent_mounts() -> None:
    content = _read_repo_file("docker-compose.yml")

    assert 'dockerfile: Dockerfile' in content
    assert 'MGHTREND_CONFIG: /app/config/mghtrend.toml' in content
    assert 'command: ["run", "--config", "/app/config/mghtrend.toml"]' in content
    for mapping in (
        "- ./config/mghtrend.toml:/app/config/mghtrend.toml:ro",
        "- ./data:/app/data",
        "- ./logs:/app/logs",
        "- ./runtime:/app/runtime",
        "- ./artifacts:/app/artifacts",
        "- ./workspaces:/app/workspaces",
    ):
        assert mapping in content


def test_dockerignore_excludes_local_state_and_secret_inputs() -> None:
    lines = set(_read_repo_file(".dockerignore").splitlines())

    for entry in (
        ".env",
        "config/mghtrend.toml",
        ".git",
        ".venv",
        ".uv-cache",
        "data/",
        "logs/",
        "runtime/",
        "artifacts/",
        "state/",
        "workspaces/",
    ):
        assert entry in lines


def test_worker_smoke_uses_foreground_cli_entrypoint() -> None:
    content = _read_repo_file("Makefile")

    assert "uv run mghtrend run --once" in content
