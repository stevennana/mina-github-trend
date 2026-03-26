# Trending discovery and candidate selection: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "016-trending-discovery-selection-acceptance-and-edge-coverage",
  "title": "Trending discovery and candidate selection: Acceptance And Edge Coverage",
  "order": 16,
  "status": "queued",
  "next_task_on_success": "017-workspace-management-static-inspection-foundation",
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

Close the remaining trending discovery and candidate selection acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for trending discovery and candidate selection
- make the remaining trending discovery and candidate selection acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned trending discovery and candidate selection slices outside this task

## Exit criteria

1. failed repositories stay suppressed for the configured 24-hour cooldown before retry
2. The task's required checks pass.

## Required checks

- make verify

## Implementation notes

- Require the relevant end-to-end scenario for trending discovery and candidate selection before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for trending discovery and candidate selection are closed in substance.
Promote only when the trending discovery and candidate selection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
