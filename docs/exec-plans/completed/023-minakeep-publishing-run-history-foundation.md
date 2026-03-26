# Minakeep publishing and run history: Foundation

```json taskmeta
{
  "id": "023-minakeep-publishing-run-history-foundation",
  "title": "Minakeep publishing and run history: Foundation",
  "order": 23,
  "status": "completed",
  "next_task_on_success": "024-minakeep-publishing-run-history-first-vertical-slice",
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
  "completed_at": "2026-03-26T18:58:47.088Z"
}
```

## Objective

Prepare the minimum foundation needed to deliver the first minakeep publishing and run history slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first minakeep publishing and run history slice
- prepare the repo contracts, docs, and checks needed to deliver the first minakeep publishing and run history path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned minakeep publishing and run history slices outside this task

## Exit criteria

1. The minimum enabling work for the first minakeep publishing and run history slice is in place.
2. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the minimum enabling work for minakeep publishing and run history is actually in place.
Promote only when the minakeep publishing and run history behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T18:47:00.000Z: restored as current task after 022-editorial-generation-retained-artifacts-acceptance-and-edge-coverage promotion.
- 2026-03-27T04:19:00+09:00: reused the existing publisher config, retained-artifact run history, repository introduction tracking, and CLI history surface instead of replacing them; added the minimum publication contracts and persistence fields so the next slice can store Minakeep note metadata without another schema reshuffle.
- 2026-03-27T04:19:00+09:00: extended SQLite migration coverage and CLI history coverage to prove persisted publication note ids and owner/public URLs round-trip cleanly before live Minakeep HTTP publishing is introduced.
- 2026-03-26T18:58:47.088Z: automatically promoted after deterministic checks and evaluator approval.
