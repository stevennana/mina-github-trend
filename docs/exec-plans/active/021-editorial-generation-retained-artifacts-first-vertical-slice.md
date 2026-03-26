# Editorial generation and retained artifacts: First Vertical Slice

```json taskmeta
{
  "id": "021-editorial-generation-retained-artifacts-first-vertical-slice",
  "title": "Editorial generation and retained artifacts: First Vertical Slice",
  "order": 21,
  "status": "queued",
  "next_task_on_success": "022-editorial-generation-retained-artifacts-acceptance-and-edge-coverage",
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

Implement the first promotion-ready editorial generation and retained artifacts slice.

## Scope

- call the OpenAI-compatible endpoint using env-provided `LLM_BASE`, `TOKEN`, and `MODEL`
- perform structured repository analysis before final note generation
- generate a title and a 600-1200 word Markdown body with source link and AI disclaimer
- validate note length and required fields before publication
- persist retained note artifacts locally for dry-runs and real runs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned editorial generation and retained artifacts slices outside this task

## Exit criteria

1. LLM requests are driven by structured evidence rather than raw repo dumps
2. generated Markdown stays semi-structured, evidence-based, and non-empty
3. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the editorial generation and retained artifacts behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
