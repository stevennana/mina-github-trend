# Docker and operator operations

## Goal
Ship a host and Docker operator workflow that keeps the same CLI contract, mounted durable state, and visible logs across amd64 and arm64 environments.

## Trigger / Entry
An operator runs the service directly on the host or through Docker Compose.

## User-Visible Behavior
- provide a Dockerfile and a Compose path that expose the same `mghtrend` CLI surface used on the host, with Compose defaulting to the foreground daemon entrypoint
- mount persistent state, artifacts, workspaces, socket/runtime files, and logs outside the image
- build the image from committed dependency inputs so operator rebuilds stay deterministic
- document operator commands for build, start, logs, status, and stop in Docker
- keep `doctor`, `worker-smoke`, and logged runtime behavior meaningful inside and outside containers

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

- the image installs `mghtrend` onto the container `PATH`, so `docker compose exec app mghtrend ...` works directly against the running container instead of requiring `uv run`
- Compose defaults to `mghtrend run --config /app/config/mghtrend.toml --log-file /app/logs/daemon.log` so the same foreground daemon entrypoint used on the host also writes operator-visible file logs inside the mounted `logs/` volume
- `config/mghtrend.toml` is the required host-side Compose prerequisite because the service reads `/app/config/mghtrend.toml` from the mounted `config/` directory
- if `config/mghtrend.toml` exists as a directory from an earlier bad bind mount, remove it with `rmdir config/mghtrend.toml` and recreate the file before retrying Compose
- the container image includes `git`, and `doctor` should remain meaningful inside the container by validating writable mounted paths plus runtime prerequisites against `/app/data`, `/app/logs`, `/app/runtime`, `/app/artifacts`, and `/app/workspaces`
- in that Docker path, `doctor` surfaces the configured mounted paths for `data`, `logs`, `runtime`, `artifacts`, and `workspaces` alongside the database, socket, PID, and prerequisite check statuses so operators can confirm the container sees the expected `/app/...` volumes
- operators can inspect the same control plane from inside the running container with `docker compose exec app mghtrend status --config /app/config/mghtrend.toml` and `docker compose exec app mghtrend stop --config /app/config/mghtrend.toml`
- operators can exercise the same one-shot foreground path used by `make worker-smoke` with `docker compose run --rm app run --once --config /app/config/mghtrend.toml`

## Validation
- the container can start with mounted volumes and reach the same daemon CLI surface
- operator documentation matches the actual image and Compose contract
- runtime startup proof remains part of the acceptance contract
