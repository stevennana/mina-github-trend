from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read_repo_file(relative_path: str) -> str:
    return (REPO_ROOT / relative_path).read_text(encoding="utf-8")


def test_dockerfile_uses_locked_dependencies_and_exposes_cli_entrypoint() -> None:
    content = _read_repo_file("Dockerfile")

    assert "apt-get install -y --no-install-recommends git" in content
    assert 'COPY pyproject.toml uv.lock README.md ./' in content
    assert "RUN uv sync --frozen --no-dev" in content
    assert 'ENV VIRTUAL_ENV=/app/.venv \\' in content
    assert 'PATH="/app/.venv/bin:$PATH"' in content
    assert 'ENTRYPOINT ["mghtrend"]' in content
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
    assert (
        'command: ["run", "--config", "/app/config/mghtrend.toml", "--log-file", '
        '"/app/logs/daemon.log"]'
    ) in content
    for mapping in (
        "- ./config:/app/config:ro",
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


def test_operator_docs_match_docker_compose_contract() -> None:
    readme = _read_repo_file("README.md")
    cli_surface = _read_repo_file("docs/CLI_SURFACE.md")
    product_spec = _read_repo_file("docs/product-specs/docker-operator-operations.md")

    for command in (
        "docker compose build app",
        "docker compose up -d app",
        "docker compose exec app mghtrend status --config /app/config/mghtrend.toml",
        "docker compose exec app mghtrend logs --config /app/config/mghtrend.toml",
        "docker compose exec app mghtrend stop --config /app/config/mghtrend.toml",
        "docker compose run --rm app run --once --config /app/config/mghtrend.toml",
    ):
        assert command in cli_surface
        assert command in product_spec

    prerequisite = (
        "cp config/mghtrend.toml.example config/mghtrend.toml"
    )
    bind_mount_note = "config/` directory into `/app/config"
    cleanup_note = "rmdir config/mghtrend.toml"
    doctor_note = "`doctor` surfaces the configured mounted paths"
    startup_proof_note = "same one-shot foreground path used by `make worker-smoke`"

    assert prerequisite in readme
    assert prerequisite in cli_surface
    assert prerequisite in product_spec
    assert bind_mount_note in readme
    assert bind_mount_note in cli_surface
    assert bind_mount_note in product_spec
    assert cleanup_note in readme
    assert cleanup_note in cli_surface
    assert cleanup_note in product_spec
    assert doctor_note in cli_surface
    assert doctor_note in product_spec
    assert startup_proof_note in cli_surface
    assert startup_proof_note in product_spec
