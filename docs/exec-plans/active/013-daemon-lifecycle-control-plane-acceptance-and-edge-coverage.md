# Daemon lifecycle and control plane: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "013-daemon-lifecycle-control-plane-acceptance-and-edge-coverage",
  "title": "Daemon lifecycle and control plane: Acceptance And Edge Coverage",
  "order": 13,
  "status": "queued",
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
  ]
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
