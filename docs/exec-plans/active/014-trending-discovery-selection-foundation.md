# Trending discovery and candidate selection: Foundation

```json taskmeta
{
  "id": "014-trending-discovery-selection-foundation",
  "title": "Trending discovery and candidate selection: Foundation",
  "order": 14,
  "status": "queued",
  "next_task_on_success": "015-trending-discovery-selection-first-vertical-slice",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/trending-discovery-selection.md"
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

Prepare the minimum foundation needed to deliver the first trending discovery and candidate selection slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first trending discovery and candidate selection slice
- prepare the repo contracts, docs, and checks needed to deliver the first trending discovery and candidate selection path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned trending discovery and candidate selection slices outside this task

## Exit criteria

1. The minimum enabling work for the first trending discovery and candidate selection slice is in place.
2. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the minimum enabling work for trending discovery and candidate selection is actually in place.
Promote only when the trending discovery and candidate selection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
