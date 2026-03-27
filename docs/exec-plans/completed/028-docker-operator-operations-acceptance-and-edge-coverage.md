# Docker and operator operations: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "028-docker-operator-operations-acceptance-and-edge-coverage",
  "title": "Docker and operator operations: Acceptance And Edge Coverage",
  "order": 28,
  "status": "completed",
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
  ],
  "completed_at": "2026-03-26T23:24:00.170Z"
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
- 2026-03-26T23:14:58.432Z: restored as current task after 027-docker-operator-operations-first-vertical-slice promotion.
- 2026-03-26T23:17:08Z: Reused the existing Dockerfile, Compose contract, installed `mghtrend` script coverage, and `worker-smoke` startup proof instead of replacing them. Closed the remaining operator explicitness gap by making `doctor` print the mounted path and prerequisite checks it already performs, added CLI E2E coverage that proves those `/app/...` and host-side runtime paths are surfaced to operators, and updated the Docker/operator docs to state that `doctor` shows the mounted volumes while the one-shot `docker compose run --rm app run --once ...` path remains the acceptance startup proof.
- 2026-03-26T23:24:00.170Z: automatically promoted after deterministic checks and evaluator approval.
