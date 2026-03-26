# Daemon lifecycle and control plane: First Vertical Slice

```json taskmeta
{
  "id": "012-daemon-lifecycle-control-plane-first-vertical-slice",
  "title": "Daemon lifecycle and control plane: First Vertical Slice",
  "order": 12,
  "status": "completed",
  "next_task_on_success": "013-daemon-lifecycle-control-plane-acceptance-and-edge-coverage",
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
  "completed_at": "2026-03-26T15:04:08.856Z"
}
```

## Objective

Implement the first promotion-ready daemon lifecycle and control plane slice.

## Scope

- support foreground daemon mode and background daemon mode
- expose lifecycle commands through the CLI and route background control through a Unix domain socket
- write runtime state including PID, current step, current run id, current repository, and next scheduled run
- support graceful shutdown and forced termination paths
- keep status and current inspection available while the daemon is idle or actively processing

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned daemon lifecycle and control plane slices outside this task

## Exit criteria

1. daemon lifecycle commands work end-to-end in substance
2. runtime state stays consistent across start, stop, and restart flows
3. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the daemon lifecycle and control plane behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T14:53:55.193Z: restored as current task after 011-daemon-lifecycle-control-plane-foundation promotion.
- 2026-03-27 00:00 KST: Reused the existing daemon/control-plane foundation in `src/mghtrend/{cli,worker,application,infrastructure}` instead of replacing it, then tightened lifecycle consistency by reconciling stale runtime state before `start` and while serving `status`/`current` after the daemon disappears.
- 2026-03-27 00:00 KST: Added CLI E2E coverage for foreground `run` lifecycle inspection/stop and for `stop --force` clearing runtime state and runtime files so the slice is proven in both daemon modes and the forced-termination path.
- 2026-03-26T15:04:08.856Z: automatically promoted after deterministic checks and evaluator approval.
