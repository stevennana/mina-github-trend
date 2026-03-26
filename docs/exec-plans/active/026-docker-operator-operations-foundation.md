# Docker and operator operations: Foundation

```json taskmeta
{
  "id": "026-docker-operator-operations-foundation",
  "title": "Docker and operator operations: Foundation",
  "order": 26,
  "status": "queued",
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
  ]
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
