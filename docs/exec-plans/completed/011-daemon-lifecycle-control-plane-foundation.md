# Daemon lifecycle and control plane: Foundation

```json taskmeta
{
  "id": "011-daemon-lifecycle-control-plane-foundation",
  "title": "Daemon lifecycle and control plane: Foundation",
  "order": 11,
  "status": "completed",
  "next_task_on_success": "012-daemon-lifecycle-control-plane-first-vertical-slice",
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
  "completed_at": "2026-03-26T14:53:55.193Z"
}
```

## Objective

Prepare the minimum foundation needed to deliver the first daemon lifecycle and control plane slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first daemon lifecycle and control plane slice
- prepare the repo contracts, docs, and checks needed to deliver the first daemon lifecycle and control plane path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned daemon lifecycle and control plane slices outside this task

## Exit criteria

1. The minimum enabling work for the first daemon lifecycle and control plane slice is in place.
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the minimum enabling work for daemon lifecycle and control plane is actually in place.
Promote only when the daemon lifecycle and control plane behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26 23:48 KST: Confirmed the repository already contained a partial daemon/control-plane foundation in `src/mghtrend/{cli,worker,application,infrastructure}` and existing integration/E2E coverage. Reused that path instead of replacing it.
- 2026-03-26 23:48 KST: Tightened the foundation around lifecycle correctness by making `start` wait for a live daemon state (preferring the Unix-socket control plane when available and falling back to persisted runtime state when the environment blocks sockets), making `stop` wait for a fully stopped daemon, clearing stale active runtime fields on shutdown, and adding restart/stop-state coverage plus a repo-local `uv` cache default so the required `make` commands can pass deterministically in this workspace.
- 2026-03-26T14:53:55.193Z: automatically promoted after deterministic checks and evaluator approval.
