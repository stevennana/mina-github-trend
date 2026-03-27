# RELIABILITY.md

## Purpose
Define the reliability expectations and failure-handling rules for mina-github-trend.

## Core Reliability Rules
- never run overlapping repository-processing jobs
- keep the daemon alive after recoverable step failures
- always attempt workspace cleanup in a `finally` path
- reconcile stale workspaces and incomplete runtime state on startup
- retain enough step and error context for operators to diagnose failures from CLI surfaces

## Verification
- `make verify` must cover parser, selection, config, and mocked integration behavior
- `make worker-smoke` must prove the daemon can boot persistent state and process a minimal scoped action
- CLI E2E tests must cover start/status/current/stop and trigger dry-run behavior
- integration tests must cover stale workspace cleanup and retry cooldown persistence

## Runtime Startup Contract
`make worker-smoke` runs `uv run mghtrend run --once`, which exercises the shipped foreground worker entrypoint instead of a separate helper path.
That bootstrap smoke path loads settings, creates runtime directories, ensures the SQLite schema, performs startup workspace repair, seeds the runtime snapshot, writes the database, marks the daemon stopped cleanly, and exits through the same worker module used for foreground/background operation.
It proves runtime preparation and persistent-state boot of the production worker path. It does not prove a full discovery, editorial, or publication cycle; those operator flows remain covered under mocked integration and CLI E2E checks inside `make verify`.

## Operator Logging
`make worker-logged` creates `logs/worker-YYYYMMDD-HHMMSS.log` and starts the daemon through `python -m mghtrend.worker.main --serve --log-file ...`.
`LOG_LEVEL` controls that manual-debug path and defaults to `INFO` when unset.
The logging setup uppercases the supplied value and falls back to `INFO` for unknown inputs; the intended operator levels are the standard Python logging levels `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL`.

## Test Strategy
Unit tests protect pure domain/application rules such as config redaction, discovery selection, editorial validation, Minakeep payload shaping, and static evidence selection.
Integration tests protect SQLite persistence, workspace cleanup boundaries, startup repair, retained artifacts, and publication retry exhaustion.
CLI E2E tests protect the operator flows required by `AGENTS.md`: init/validate-config, daemon lifecycle over the control plane, dry-run retention, mocked success and failure publication paths, and forced-stop recovery.
Promotion stays blocked when the task's required commands fail, even if the code looks correct by inspection.

## Known Gaps
- `make worker-smoke` is intentionally a bootstrap smoke proof; it does not fetch GitHub Trending or contact the configured LLM or Minakeep services.
- Publication retries are immediate and capped by `publisher.max_retries`; there is no exponential backoff or circuit breaker yet.
- Crash recovery is restart-safe, but unattended process relaunch still depends on an external supervisor such as Docker restart policy or a service manager.

## Environment-Specific Verification Blockers
None currently recorded for the required task contract. `make verify` and `make worker-smoke` both passed in the repository environment on 2026-03-27.
