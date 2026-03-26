# Daemon lifecycle and control plane: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "013-daemon-lifecycle-control-plane-acceptance-and-edge-coverage",
  "title": "Daemon lifecycle and control plane: Acceptance And Edge Coverage",
  "order": 13,
  "status": "completed",
  "next_task_on_success": "014-trending-discovery-selection-foundation",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/daemon-lifecycle-control-plane.md"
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
  "completed_at": "2026-03-26T15:37:07.867Z"
}
```

## Objective

Close the remaining daemon lifecycle and control plane acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for daemon lifecycle and control plane
- make the remaining daemon lifecycle and control plane acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned daemon lifecycle and control plane slices outside this task

## Exit criteria

1. `make worker-smoke` and required CLI tests prove the startup path is viable
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Implementation notes

- Require the relevant end-to-end scenario for daemon lifecycle and control plane before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for daemon lifecycle and control plane are closed in substance.
Promote only when the daemon lifecycle and control plane behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T15:04:08.856Z: restored as current task after 012-daemon-lifecycle-control-plane-first-vertical-slice promotion.
- 2026-03-27 00:29 KST: Reused the existing daemon/control-plane implementation in `src/mghtrend/{cli,worker,application,infrastructure}` and closed the remaining acceptance gap by documenting forced-kill recovery explicitly and adding CLI E2E coverage for stale runtime reconciliation plus stale workspace cleanup on the next startup.
- 2026-03-27 00:33 KST: Replaced the fallback PID-only liveness check with a runtime heartbeat file so stale-state recovery still works when the Unix socket is unavailable and a force-killed daemon leaves a zombie PID; `UV_CACHE_DIR=.uv-cache make verify` and `UV_CACHE_DIR=.uv-cache make worker-smoke` both passed.
- 2026-03-26T15:37:07.867Z: automatically promoted after deterministic checks and evaluator approval.
