# Trending discovery and candidate selection: First Vertical Slice

```json taskmeta
{
  "id": "015-trending-discovery-selection-first-vertical-slice",
  "title": "Trending discovery and candidate selection: First Vertical Slice",
  "order": 15,
  "status": "queued",
  "next_task_on_success": "016-trending-discovery-selection-acceptance-and-edge-coverage",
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

Implement the first promotion-ready trending discovery and candidate selection slice.

## Scope

- fetch the GitHub Trending repositories page and capture raw fetch metadata
- parse repository full names and URLs while preserving page order as rank
- fail gracefully and log enough metadata when parsing breaks
- compare candidates against persistent publication history and retry cooldown state
- select exactly one highest-ranked eligible repository or record a no-candidate result

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned trending discovery and candidate selection slices outside this task

## Exit criteria

1. parser behavior is fixture-driven and resilient to expected markup variations
2. published repositories are never selected again
3. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the trending discovery and candidate selection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
