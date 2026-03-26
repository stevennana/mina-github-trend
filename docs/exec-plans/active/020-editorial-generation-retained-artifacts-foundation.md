# Editorial generation and retained artifacts: Foundation

```json taskmeta
{
  "id": "020-editorial-generation-retained-artifacts-foundation",
  "title": "Editorial generation and retained artifacts: Foundation",
  "order": 20,
  "status": "queued",
  "next_task_on_success": "021-editorial-generation-retained-artifacts-first-vertical-slice",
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
  ]
}
```

## Objective

Prepare the minimum foundation needed to deliver the first editorial generation and retained artifacts slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first editorial generation and retained artifacts slice
- prepare the repo contracts, docs, and checks needed to deliver the first editorial generation and retained artifacts path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned editorial generation and retained artifacts slices outside this task

## Exit criteria

1. The minimum enabling work for the first editorial generation and retained artifacts slice is in place.
2. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the minimum enabling work for editorial generation and retained artifacts is actually in place.
Promote only when the editorial generation and retained artifacts behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
