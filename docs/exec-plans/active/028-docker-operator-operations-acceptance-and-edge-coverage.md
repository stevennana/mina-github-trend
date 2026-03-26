# Docker and operator operations: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "028-docker-operator-operations-acceptance-and-edge-coverage",
  "title": "Docker and operator operations: Acceptance And Edge Coverage",
  "order": 28,
  "status": "queued",
  "next_task_on_success": "029-hardening-and-maintenance",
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

Close the remaining docker and operator operations acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for docker and operator operations
- make the remaining docker and operator operations acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned docker and operator operations slices outside this task

## Exit criteria

1. runtime startup proof remains part of the acceptance contract
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Implementation notes

- Require the relevant end-to-end scenario for docker and operator operations before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for docker and operator operations are closed in substance.
Promote only when the docker and operator operations behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
