# Minakeep publishing and run history: First Vertical Slice

```json taskmeta
{
  "id": "024-minakeep-publishing-run-history-first-vertical-slice",
  "title": "Minakeep publishing and run history: First Vertical Slice",
  "order": 24,
  "status": "completed",
  "next_task_on_success": "025-minakeep-publishing-run-history-acceptance-and-edge-coverage",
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
  "completed_at": "2026-03-26T19:16:58.898Z"
}
```

## Objective

Implement the first promotion-ready minakeep publishing and run history slice.

## Scope

- build a publisher request for `POST /api/open/notes` using `title`, `markdown`, and optional `isPublished` only
- read `API_KEY` and `SITE_URL` from the configuration layer without committing them to tracked files
- create private Minakeep notes by default on real runs and skip remote publication on dry-runs
- persist note id, owner URL, public URL, run metadata, repository history, and final errors
- mark repositories as introduced only after successful publication

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned minakeep publishing and run history slices outside this task

## Exit criteria

1. successful publication records the repository as introduced
2. failed publication does not mark the repository as introduced
3. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the minakeep publishing and run history behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T18:58:47.088Z: restored as current task after 023-minakeep-publishing-run-history-foundation promotion.
- 2026-03-27T04:12:05+0900: reused the existing publication contracts, config env loading, SQLite publication fields, repository introduction tracking, and CLI history surface instead of replacing them; added the first live Minakeep publication path with private-by-default requests, dry-run publication skipping, persisted run/repository publication metadata, and introduction marking only after successful publication.
- 2026-03-27T04:12:05+0900: added unit, integration, and daemon-backed CLI E2E coverage for exact publisher request shape, retry exhaustion, successful introduction persistence, and failure without repository introduction; `UV_CACHE_DIR=$PWD/.uv-cache make verify` passed.
- 2026-03-26T19:16:58.898Z: automatically promoted after deterministic checks and evaluator approval.
