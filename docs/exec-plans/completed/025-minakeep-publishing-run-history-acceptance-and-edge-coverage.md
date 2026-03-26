# Minakeep publishing and run history: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "025-minakeep-publishing-run-history-acceptance-and-edge-coverage",
  "title": "Minakeep publishing and run history: Acceptance And Edge Coverage",
  "order": 25,
  "status": "completed",
  "next_task_on_success": "026-docker-operator-operations-foundation",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/minakeep-publishing-run-history.md"
  ],
  "required_commands": [
    "make verify"
  ],
  "required_files": [],
  "human_review_triggers": [
    "The task broadens into unrelated feature work.",
    "The deterministic checks do not actually prove the claimed behavior."
  ],
  "completed_at": "2026-03-26T19:25:11.976Z"
}
```

## Objective

Close the remaining minakeep publishing and run history acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for minakeep publishing and run history
- make the remaining minakeep publishing and run history acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned minakeep publishing and run history slices outside this task

## Exit criteria

1. dry-runs preserve artifacts and run history without contacting the Minakeep API
2. The task's required checks pass.

## Required checks

- make verify

## Implementation notes

- Require the relevant end-to-end scenario for minakeep publishing and run history before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for minakeep publishing and run history are closed in substance.
Promote only when the minakeep publishing and run history behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T19:16:58.898Z: restored as current task after 024-minakeep-publishing-run-history-first-vertical-slice promotion.
- 2026-03-26T19:18:48Z: reviewed the existing worker, CLI history, and publication persistence paths; found the vertical slice already implemented and reused it instead of replacing it.
- 2026-03-26T19:18:48Z: tightened dry-run acceptance coverage by asserting configured Minakeep publication stays uncalled while artifacts and run history are still retained, and made that no-contact dry-run contract explicit in the product spec.
- 2026-03-26T19:21:13Z: `make verify` passed after the dry-run no-contact coverage/doc updates.
- 2026-03-26T19:25:11.976Z: automatically promoted after deterministic checks and evaluator approval.
