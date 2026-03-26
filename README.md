# mina-github-trend

a Python daemon and Rich CLI that turns GitHub Trending repositories into evidence-based Markdown notes for Minakeep

## Bootstrap status

This repository is currently at the bootstrap-foundation stage. The docs tree, Rich CLI surface, runtime config, SQLite-backed daemon foundation, Ralph loop, and Docker/operator assets are in place, while the actual discovery, analysis, and publication feature slices remain queued under `docs/exec-plans/active/`.

## Development Harness

- `uv` manages the environment and runs the toolchain.
- `make lint` runs Ruff.
- `make typecheck` runs mypy over `src/`.
- `make test-unit`, `make test-integration`, and `make test-e2e` run the three test tiers.
- `make verify` is the promotion gate: lint, typecheck, and all tests.
- `make worker-smoke` proves the foreground daemon entrypoint and runtime path can boot.
- `make worker-logged` runs the worker with operator-visible logs under `logs/`.

## Entry Points

- CLI command: `mghtrend`
- Python package: `mghtrend`

## Quick start

1. `uv sync --extra dev`
2. `cp .env.example .env`
3. `uv run mghtrend init`
4. export `LLM_BASE`, `TOKEN`, `MODEL`, `SITE_URL`, and `API_KEY`
5. `uv run mghtrend validate-config`
6. `uv run mghtrend start`

The generated `config/mghtrend.toml` is intentionally non-secret. The external service credentials remain environment-only.

## Docker

The foundation ships with a `Dockerfile` and `docker-compose.yml`. The image exposes the same `mghtrend` CLI used on the host, and the Compose service defaults to `run --config /app/config/mghtrend.toml` against mounted `data/`, `logs/`, `runtime/`, `artifacts/`, and `workspaces/` directories so daemon state and retained note artifacts survive container restarts.

Before running the Compose path, create the host-mounted config file with either `cp config/mghtrend.toml.example config/mghtrend.toml` or `uv run mghtrend init --config config/mghtrend.toml`. That file stays outside the image and is the `/app/config/mghtrend.toml` bind mount used by `docker compose up`, `docker compose exec`, and `docker compose run`.
