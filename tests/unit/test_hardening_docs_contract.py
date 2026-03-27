from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _read_repo_file(relative_path: str) -> str:
    return (REPO_ROOT / relative_path).read_text(encoding="utf-8")


def test_reliability_doc_tracks_runtime_proof_and_explicit_debt() -> None:
    reliability = _read_repo_file("docs/RELIABILITY.md")
    readme = _read_repo_file("README.md")

    assert "uv run mghtrend run --once" in reliability
    assert "`make worker-logged` creates `logs/worker-YYYYMMDD-HHMMSS.log`" in reliability
    assert "`LOG_LEVEL` controls that manual-debug path" in reliability
    assert "does not prove a full discovery, editorial, or publication cycle" in reliability
    assert "there is no exponential backoff or circuit breaker yet" in reliability
    assert "proof-of-concept for the [`mina-ralph-loop-bootstrap-python-cli`]" in readme
    assert "pipx install ." in readme
    assert "pipx uninstall mina-github-trend" in readme
    assert "python3 -m pip uninstall mina-github-trend" in readme
    assert "uv run mghtrend run --once --config config/mghtrend.toml" in readme
    assert '`run` means "run the daemon in the foreground in this terminal."' in readme
    assert '`start` means "launch the same daemon as a detached background process' in readme
    assert "docker compose exec app mghtrend status --config /app/config/mghtrend.toml" in readme
    assert "`make worker-smoke` remains the narrow foreground bootstrap proof" in readme


def test_security_doc_tracks_current_guards_and_known_debt() -> None:
    security = _read_repo_file("docs/SECURITY.md")
    quality = _read_repo_file("docs/QUALITY_SCORE.md")

    assert "skip symlinked files, binary files, ignored dependency/build directories" in security
    assert (
        "app-managed run workspaces marked by the repository's managed-workspace marker"
        in security
    )
    assert "only `title`, `markdown`, and optional `isPublished` are emitted" in security
    assert "token_supplied" in security
    assert "api_key_supplied" in security
    assert "not separately authenticated" in security
    assert "not content-classification based" in security
    assert "| Discovery and selection | 4 |" in quality
    assert "| Runtime model | 3 |" in quality
    assert "record bounded debt explicitly" in quality
