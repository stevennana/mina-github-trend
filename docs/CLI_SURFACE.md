# CLI_SURFACE.md

## Goal
Describe the operator-facing command surface of mina-github-trend so an agent can implement the CLI without guessing the workflow model.

## Tech Direction
- Python CLI application
- Typer-based command tree
- rich terminal output where useful
- worker/runtime commands for unattended operation

## Command Groups
### Configuration
- `init`: create the default directory layout, baseline TOML config, and example env guidance
- `validate-config`: verify config syntax, paths, and required secrets for the chosen mode
- `show-config`: print the effective config with sensitive values redacted

### Service lifecycle
- `run`: run the daemon loop in the foreground, with optional `--log-file PATH` for operator-visible file logs
- `start`: launch the daemon in the background and register the Unix socket control plane
- `stop`: request a graceful stop over the socket
- `stop --force`: force termination when graceful stop is not enough
- `restart`: stop then start the background daemon
- `status`: show runtime status, PID, next run, last run, and current state

### Operations
- `trigger`: request an immediate run
- `trigger --dry-run`: request an immediate run that writes artifacts locally and skips Minakeep publication
- `trigger --candidates-file PATH`: optional deterministic candidate injection for testing or troubleshooting discovery, selection, inspection, and editorial retention without fetching GitHub Trending
- `cleanup`: remove stale workspaces and reconcile stale runtime state
- `doctor`: verify runtime prerequisites such as writable directories, `git`, secrets, and optional endpoint reachability

### Inspection
- `current`: show the current in-progress step and selected repository, if any
- `history`: show recent run history or repository-specific history, including retained note paths, final errors, and persisted publication metadata when available for operator audit/troubleshooting
- `logs`: print or follow daemon logs with filters for run id, repository, and level

## Primary Flows
### Fresh install and first start
1. operator runs `mghtrend init`
2. operator adds secrets through env vars and edits the TOML config if needed
3. operator runs `mghtrend validate-config`
4. operator starts the daemon with `mghtrend start` or `mghtrend run`

### Normal unattended cycle
1. scheduler wakes on the configured cron expression every 6 hours by default
2. daemon fetches and parses GitHub Trending
3. daemon selects the highest-ranked eligible repository
4. daemon clones shallowly, gathers evidence, analyzes, generates Markdown, publishes privately by default, and records artifacts
5. daemon cleans the workspace and returns to idle

### Manual intervention and troubleshooting
1. operator checks `mghtrend status` or `mghtrend current`
2. operator tails `mghtrend logs --follow` when needed
3. operator runs `mghtrend trigger --dry-run` to inspect output without remote publication
4. operator uses `mghtrend history` to find the retained `note.md` path for successful editorial runs or the final retained-artifact failure metadata path for failed editorial validation
5. after a forced kill or crash, `status` and `current` reconcile stale runtime state instead of showing a phantom running daemon
6. the next `mghtrend start` repairs stale runtime files and removes stale workspaces before resuming service
7. operator uses `mghtrend cleanup` for manual hygiene when needed, even though startup repair handles the normal stale-runtime path
8. cleanup and startup repair only remove managed run workspaces; unrelated directories under the configured workspace root are preserved

## CLI Rules
- default output is human-readable Rich output, but commands should degrade cleanly in non-TTY environments
- structured data or machine-oriented output must stay script-safe when added later
- warnings and diagnostics go to stderr; primary command results go to stdout
- secret values are always redacted in CLI output and logs
- commands that change remote behavior must expose dry-run or explicit override paths where practical

## Operator Notes
- the background daemon and CLI communicate through a Unix domain socket on host installs and inside the container
- the Docker image installs `mghtrend` onto the container `PATH`, so `docker compose exec app mghtrend ...` reaches the same CLI surface as the host install while Compose still defaults the container command to `run --config /app/config/mghtrend.toml --log-file /app/logs/daemon.log`
- if `config/mghtrend.toml` ever exists as a directory instead of a file, fix the host setup with `rmdir config/mghtrend.toml` and recreate it before starting Compose
- when Unix domain sockets are unavailable in a restricted environment, the same control-plane commands may transparently fall back to a local loopback endpoint so operator behavior stays equivalent
- if the daemon disappears without a graceful shutdown, operator inspection commands surface recovered stale state and the next startup performs runtime/workspace repair automatically
- real runs create private Minakeep notes by default; a later override path may publish immediately
- note artifacts are retained locally for both dry-runs and real runs to support audit and troubleshooting
- when editorial generation fails after prompt capture, the retained artifact directory still keeps `retained-artifact.json` with the failure stage and error so operators can inspect the partial run without opening SQLite
- Docker and host installs should expose the same CLI commands and config semantics

## Docker Operator Commands
Before running these commands, create the host config file with `cp config/mghtrend.toml.example config/mghtrend.toml` or `uv run mghtrend init --config config/mghtrend.toml`. Compose bind-mounts the host `config/` directory into `/app/config`; `mghtrend.toml` is not baked into the image.

```text
docker compose build app
docker compose up -d app
docker compose exec app mghtrend status --config /app/config/mghtrend.toml
docker compose exec app mghtrend logs --config /app/config/mghtrend.toml
docker compose exec app mghtrend stop --config /app/config/mghtrend.toml
docker compose run --rm app run --once --config /app/config/mghtrend.toml
```

- `config/mghtrend.toml` is the required host-side Compose prerequisite because the service reads `/app/config/mghtrend.toml` from the mounted `config/` directory
- the Compose service mounts `data`, `logs`, `runtime`, `artifacts`, and `workspaces` from the host into `/app/...` so SQLite state, retained artifacts, workspaces, control-plane files, and file logs survive container replacement
- operators can run `docker compose exec app mghtrend doctor --config /app/config/mghtrend.toml` to verify the mounted paths and in-container prerequisites before or after startup
- in that Docker path, `doctor` surfaces the configured mounted paths for `data`, `logs`, `runtime`, `artifacts`, and `workspaces` alongside the database, socket, PID, and prerequisite check statuses so operators can confirm the container sees the expected `/app/...` volumes
- the one-shot container smoke path is `docker compose run --rm app run --once --config /app/config/mghtrend.toml`, which exercises the same one-shot foreground path used by `make worker-smoke`

## CLI Non-Goals for v1
- no interactive TUI dashboard in v1
- no browser-only log viewer or web admin panel
- no requirement for shelling into SQLite directly for normal operation
