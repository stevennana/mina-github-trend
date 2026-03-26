# Editorial generation and retained artifacts: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "022-editorial-generation-retained-artifacts-acceptance-and-edge-coverage",
  "title": "Editorial generation and retained artifacts: Acceptance And Edge Coverage",
  "order": 22,
  "status": "completed",
  "next_task_on_success": "023-minakeep-publishing-run-history-foundation",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/editorial-generation-retained-artifacts.md"
  ],
  "required_commands": [
    "make verify"
  ],
  "required_files": [],
  "human_review_triggers": [
    "The task broadens into unrelated feature work.",
    "The deterministic checks do not actually prove the claimed behavior."
  ],
  "completed_at": "2026-03-26T18:47:00.000Z"
}
```

## Objective

Close the remaining editorial generation and retained artifacts acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for editorial generation and retained artifacts
- make the remaining editorial generation and retained artifacts acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned editorial generation and retained artifacts slices outside this task

## Exit criteria

1. artifact retention supports operator audit and troubleshooting flows
2. The task's required checks pass.

## Required checks

- make verify

## Implementation notes

- Require the relevant end-to-end scenario for editorial generation and retained artifacts before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for editorial generation and retained artifacts are closed in substance.
Promote only when the editorial generation and retained artifacts behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T18:33:31.961Z: restored as current task after 021-editorial-generation-retained-artifacts-first-vertical-slice promotion.
- 2026-03-27T03:41:50+0900: reused the existing editorial retention service, worker trigger path, SQLite run history, and CLI history surface instead of replacing them; added retained failure metadata with explicit stage/error capture so invalid editorial output still leaves operator-auditable artifacts in `retained-artifact.json`.
- 2026-03-27T03:41:50+0900: extended unit, integration, and daemon-backed CLI E2E coverage to prove successful runs surface retained note paths through `history` and failed editorial validation preserves inspectable artifact metadata plus final-error context for troubleshooting.
- 2026-03-26T18:47:00.000Z: automatically promoted after deterministic checks and evaluator approval.
