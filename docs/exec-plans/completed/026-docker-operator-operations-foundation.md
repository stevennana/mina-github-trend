# Docker and operator operations: Foundation

```json taskmeta
{
  "id": "026-docker-operator-operations-foundation",
  "title": "Docker and operator operations: Foundation",
  "order": 26,
  "status": "completed",
  "next_task_on_success": "027-docker-operator-operations-first-vertical-slice",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/docker-operator-operations.md"
  ],
  "required_commands": [
    "make verify",
    "make worker-smoke"
  ],
  "required_files": [],
  "human_review_triggers": [
    "The task broadens into unrelated feature work.",
    "The deterministic checks do not actually prove the claimed behavior."
  ],
  "completed_at": "2026-03-26T19:36:19.249Z"
}
```

## Objective

Prepare the minimum foundation needed to deliver the first docker and operator operations slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first docker and operator operations slice
- prepare the repo contracts, docs, and checks needed to deliver the first docker and operator operations path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned docker and operator operations slices outside this task

## Exit criteria

1. The minimum enabling work for the first docker and operator operations slice is in place.
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the minimum enabling work for docker and operator operations is actually in place.
Promote only when the docker and operator operations behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T19:25:11.976Z: restored as current task after 025-minakeep-publishing-run-history-acceptance-and-edge-coverage promotion.
- 2026-03-27T04:18:00+09:00: Reused the existing `Dockerfile`, `docker-compose.yml`, CLI runtime path, and `worker-smoke` target instead of replacing them, then tightened the Docker foundation around the shared `mghtrend` CLI contract, locked `uv` dependency inputs, and added a `.dockerignore` so local state and config secrets stay out of the Docker build context.
- 2026-03-27T04:18:00+09:00: Added deterministic unit coverage for the Docker/operator repo contract so `make verify` now proves the image entrypoint, Compose command/mounts, Docker ignore rules, and `worker-smoke` foreground-daemon path expected by the first vertical slice.
- 2026-03-27T04:31:39+09:00: `make verify` passed with the new Docker/operator contract coverage included, and `make worker-smoke` passed through `uv run mghtrend run --once`, confirming the shared foreground-daemon entrypoint still boots after the foundation changes.
- 2026-03-26T19:36:19.249Z: automatically promoted after deterministic checks and evaluator approval.
