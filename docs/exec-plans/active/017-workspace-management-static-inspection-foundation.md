# Workspace management and static repository inspection: Foundation

```json taskmeta
{
  "id": "017-workspace-management-static-inspection-foundation",
  "title": "Workspace management and static repository inspection: Foundation",
  "order": 17,
  "status": "queued",
  "next_task_on_success": "018-workspace-management-static-inspection-first-vertical-slice",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/workspace-management-static-inspection.md"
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

Prepare the minimum foundation needed to deliver the first workspace management and static repository inspection slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first workspace management and static repository inspection slice
- prepare the repo contracts, docs, and checks needed to deliver the first workspace management and static repository inspection path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned workspace management and static repository inspection slices outside this task

## Exit criteria

1. The minimum enabling work for the first workspace management and static repository inspection slice is in place.
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the minimum enabling work for workspace management and static repository inspection is actually in place.
Promote only when the workspace management and static repository inspection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
