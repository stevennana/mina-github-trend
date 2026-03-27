# mina-github-trend

a Python daemon and Rich CLI that turns GitHub Trending repositories into evidence-based Markdown notes for Minakeep

## What this project does

`mina-github-trend` is an operator-facing service that periodically reviews GitHub Trending repositories and turns one selected candidate into a retained Markdown note. The daemon fetches the trending page, performs static repository inspection, generates an evidence-based write-up, and either publishes the result to Minakeep or keeps the generated artifacts locally for audit and troubleshooting.

If you are seeing this repository for the first time, the simplest way to understand it is:

- it discovers a candidate repository from GitHub Trending
- it inspects the repository without executing project code
- it generates a Markdown note from gathered evidence
- it stores run state in SQLite and retains note artifacts on disk
- it can publish the note to Minakeep when the publisher environment is configured

## Why this repository exists

This repository is both a usable project and a proof-of-concept for the [`mina-ralph-loop-bootstrap-python-cli`](https://github.com/stevennana/mina-ralph-loop-bootstrap-python-cli) skill.

That means the repo is intentionally shaped around:

- docs-first product and architecture planning
- Ralph-style exec plans and promotion gates
- deterministic verification commands such as `make verify` and `make worker-smoke`
- a practical reference implementation of the bootstrap flow, not only a generated skeleton

If you want to evaluate the skill, this repo shows what the resulting project structure, docs, CLI surface, Docker contract, and task loop can look like. If you just want to run the service, the sections below are enough to get started.

## Prerequisites

- Python 3.12+
- `uv` for the repo-local quick start
- `pipx` if you want an isolated global CLI install from this checkout
- `git`
- Docker Desktop or Docker Engine if you want the container path
- runtime environment variables for the LLM and Minakeep publisher:
  - `LLM_BASE`
  - `TOKEN`
  - `MODEL`
  - `SITE_URL`
  - `API_KEY`

`config/mghtrend.toml` is intentionally non-secret. Secrets stay in environment variables and should not be committed.

## Install the CLI without uv

If you want `mghtrend` available as a normal shell command without using `uv run`, install it from this repository checkout with `pipx`.

Recommended global install:

```bash
python3 -m pip install --user pipx
python3 -m pipx ensurepath
pipx install .
mghtrend --help
```

Recommended uninstall:

```bash
pipx uninstall mina-github-trend
```

This repository is not published to PyPI yet, so the install source is the local checkout, not `pip install mina-github-trend` from the public package index.

If you prefer standard `pip`, you can also install from this checkout with:

```bash
python3 -m pip install --user .
```

and uninstall with:

```bash
python3 -m pip uninstall mina-github-trend
```

`uv run mghtrend ...` remains the easiest way to run the CLI directly from source while working in the repository, but it is not the only supported way to use the tool.

## Local quick start

1. Install dependencies.

```bash
uv sync --extra dev
```

2. Copy the example environment file as a local template.

```bash
cp .env.example .env
```

3. Create the config file.

```bash
cp config/mghtrend.toml.example config/mghtrend.toml
```

You can also generate it with:

```bash
uv run mghtrend init --config config/mghtrend.toml
```

4. Provide the required runtime environment variables in your shell, env loader, or container environment.

5. Validate the configuration.

```bash
uv run mghtrend validate-config --config config/mghtrend.toml
```

If `SITE_URL` and `API_KEY` are missing, validation fails because Minakeep publication is enabled in the default config.

6. Check runtime paths and current status.

```bash
uv run mghtrend doctor --config config/mghtrend.toml
```

7. Run the smallest real execution path.

```bash
uv run mghtrend run --once --config config/mghtrend.toml
```

`run --once` is the best first proof for a new user because it exercises the foreground worker path without requiring the background daemon lifecycle.

More generally, `run` means "run the daemon in the foreground in this terminal." It is the right choice when you are developing, debugging, or want the current shell session to stay attached to the process. `run --once` is the smallest proof path because it performs one scoped worker cycle and exits.

8. Start the background daemon when you want unattended operation.

```bash
uv run mghtrend start --config config/mghtrend.toml
```

`start` means "launch the same daemon as a detached background process and return control to the shell." It is the right choice when you want unattended operation and plan to manage the service afterward with CLI commands instead of keeping the process attached to your terminal.

In short:

- `run` keeps the daemon in the current terminal session
- `start` spawns the daemon in the background

After `start`, use `status`, `current`, `logs`, and `stop` to operate the running service.

## Docker quick start

The repository ships with a `Dockerfile` and `docker-compose.yml`. The container exposes the same `mghtrend` CLI used on the host.

Before starting Compose, create the host config file:

```bash
cp config/mghtrend.toml.example config/mghtrend.toml
```

or:

```bash
uv run mghtrend init --config config/mghtrend.toml
```

Compose mounts the host `config/` directory into `/app/config`, and the service reads `/app/config/mghtrend.toml` from there. It also mounts `data/`, `logs/`, `runtime/`, `artifacts/`, and `workspaces/` so state, logs, and retained note artifacts survive container replacement.

Start with:

```bash
docker compose build app
docker compose up -d app
docker compose exec app mghtrend status --config /app/config/mghtrend.toml
docker compose exec app mghtrend logs --config /app/config/mghtrend.toml
docker compose exec app mghtrend stop --config /app/config/mghtrend.toml
```

For the one-shot foreground proof inside Docker:

```bash
docker compose run --rm app run --once --config /app/config/mghtrend.toml
```

Use this command to confirm the container sees the expected mounted paths:

```bash
docker compose exec app mghtrend doctor --config /app/config/mghtrend.toml
```

### Docker troubleshooting

If `config/mghtrend.toml` accidentally became a directory from an earlier bad bind mount, fix the host path first:

```bash
rmdir config/mghtrend.toml
cp config/mghtrend.toml.example config/mghtrend.toml
```

## Common commands

- `uv run mghtrend init --config config/mghtrend.toml`: create the default config and runtime directories
- `uv run mghtrend validate-config --config config/mghtrend.toml`: verify config syntax, paths, and required secrets
- `uv run mghtrend show-config --config config/mghtrend.toml`: inspect the effective config with secrets redacted
- `uv run mghtrend doctor --config config/mghtrend.toml`: inspect current runtime health and configured paths
- `uv run mghtrend run --config config/mghtrend.toml`: run the daemon in the foreground
- `uv run mghtrend start --config config/mghtrend.toml`: start the background daemon
- `uv run mghtrend status --config config/mghtrend.toml`: show daemon status
- `uv run mghtrend current --config config/mghtrend.toml`: show the current step and selected repository
- `uv run mghtrend trigger --config config/mghtrend.toml`: request an immediate run from the background daemon
- `uv run mghtrend history --config config/mghtrend.toml`: inspect recent runs and retained note artifacts
- `uv run mghtrend logs --config config/mghtrend.toml`: print recent daemon logs
- `uv run mghtrend stop --config config/mghtrend.toml`: stop the background daemon
- `uv run mghtrend cleanup --config config/mghtrend.toml`: remove stale runtime files and workspaces

## Files and directories

- `config/`: non-secret TOML configuration
- `data/`: SQLite database and persistent runtime state
- `logs/`: daemon and manual operator logs
- `runtime/`: PID file, control socket, and runtime coordination files
- `artifacts/`: retained generated notes and failure metadata
- `workspaces/`: managed shallow clones and temporary repository inspection state

## Project status

The v1 single-process daemon, Rich CLI, SQLite runtime state, static repository inspection, retained editorial artifacts, Minakeep publication path, and Docker/operator contract are implemented behind deterministic checks. `make worker-smoke` remains the narrow foreground bootstrap proof, while fuller mocked operator flows remain under `make verify`.

## Development harness

- `uv` manages the environment and runs the toolchain.
- `make lint` runs Ruff.
- `make typecheck` runs mypy over `src/`.
- `make test-unit`, `make test-integration`, and `make test-e2e` run the three test tiers.
- `make verify` is the promotion gate: lint, typecheck, and all tests.
- `make worker-smoke` proves the foreground daemon entrypoint and runtime path can boot.
- `make worker-logged` runs the worker with operator-visible logs under `logs/`.

## More docs

- `docs/CLI_SURFACE.md` for the operator command model
- `docs/product-specs/index.md` for product and feature specs
- `docs/references/minakeep-external-note-api.md` for the Minakeep note publication contract
- `docs/RELIABILITY.md` for runtime guarantees and known gaps
- `docs/SECURITY.md` for current security boundaries and debt
