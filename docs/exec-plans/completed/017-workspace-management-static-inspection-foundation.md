# Workspace management and static repository inspection: Foundation

```json taskmeta
{
  "id": "017-workspace-management-static-inspection-foundation",
  "title": "Workspace management and static repository inspection: Foundation",
  "order": 17,
  "status": "completed",
  "next_task_on_success": "018-workspace-management-static-inspection-first-vertical-slice",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/workspace-management-static-inspection.md"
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
  "completed_at": "2026-03-26T17:06:30.878Z"
}
```

## Objective

Prepare the minimum foundation needed to deliver the first workspace management and static repository inspection slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first workspace management and static repository inspection slice
- prepare the repo contracts, docs, and checks needed to deliver the first workspace management and static repository inspection path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned workspace management and static repository inspection slices outside this task

## Exit criteria

1. The minimum enabling work for the first workspace management and static repository inspection slice is in place.
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the minimum enabling work for workspace management and static repository inspection is actually in place.
Promote only when the workspace management and static repository inspection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T16:48:45.052Z: restored as current task after 016-trending-discovery-selection-acceptance-and-edge-coverage promotion.
- 2026-03-27 02:02 KST: Reused the existing workspace root, stale-workspace cleanup, daemon trigger, and snapshot/run-history wiring instead of replacing them, then added the minimum new foundation in `src/mghtrend/domain/workspace.py` and `src/mghtrend/application/workspace.py` for run-scoped workspace creation, constrained local-repo cloning, static README/manifest/tree evidence capture, and guaranteed cleanup on both success and failure.
- 2026-03-27 02:02 KST: Wired the deterministic trigger path in `src/mghtrend/worker/main.py` so `trigger --dry-run --candidates-file ...` can advance a selected local repository into `workspace-inspection` without broadening the live GitHub fetch path yet, and updated `docs/CLI_SURFACE.md` to document that early local inspection use case.
- 2026-03-27 02:02 KST: Added unit, integration, and CLI E2E proof for the new foundation slice, including secret-file exclusion from evidence, cleanup boundary protection, successful and failed workspace cleanup, daemon-triggered local inspection, and operator-visible status/history behavior; `UV_CACHE_DIR=$PWD/.uv-cache make verify` and `UV_CACHE_DIR=$PWD/.uv-cache make worker-smoke` both passed.
- 2026-03-26T17:06:30.878Z: automatically promoted after deterministic checks and evaluator approval.
