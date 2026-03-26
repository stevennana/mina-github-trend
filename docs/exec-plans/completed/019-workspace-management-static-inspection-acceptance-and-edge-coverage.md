# Workspace management and static repository inspection: Acceptance And Edge Coverage

```json taskmeta
{
  "id": "019-workspace-management-static-inspection-acceptance-and-edge-coverage",
  "title": "Workspace management and static repository inspection: Acceptance And Edge Coverage",
  "order": 19,
  "status": "completed",
  "next_task_on_success": "020-editorial-generation-retained-artifacts-foundation",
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
  "completed_at": "2026-03-26T17:44:27.281Z"
}
```

## Objective

Close the remaining workspace management and static repository inspection acceptance, edge-case, and coverage gaps.

## Scope

- close the remaining acceptance and edge-case gaps for workspace management and static repository inspection
- make the remaining workspace management and static repository inspection acceptance criteria and edge handling explicit in implementation and docs

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned workspace management and static repository inspection slices outside this task

## Exit criteria

1. cleanup logic stays constrained to the configured workspace root
2. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Implementation notes

- Require the relevant end-to-end scenario for workspace management and static repository inspection before promotion.

## Evaluator notes

Promote only when the remaining acceptance and edge-case gaps for workspace management and static repository inspection are closed in substance.
Promote only when the workspace management and static repository inspection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T17:24:52.326Z: restored as current task after 018-workspace-management-static-inspection-first-vertical-slice promotion.
- 2026-03-27T10:09:00+09:00: Reused the existing workspace creation, stale cleanup, startup repair, and static evidence-selection seams instead of replacing them, then tightened the remaining edge handling by rejecting run ids that escape the configured workspace root and by making stale cleanup skip symlinked or unmanaged workspace-root entries explicitly.
- 2026-03-27T10:09:00+09:00: Closed the remaining static-inspection acceptance gap around repo-controlled symlinks by ignoring symlinked README, manifest, and source candidates so evidence cannot walk outside the cloned repository tree, and updated the product spec to make those boundaries explicit.
- 2026-03-27T11:31:00+09:00: Added focused unit, integration, and CLI E2E coverage for workspace-root escape rejection, symlinked repository evidence exclusion, and symlink-safe workspace cleanup behavior. `UV_CACHE_DIR=$PWD/.uv-cache make verify` passed and `UV_CACHE_DIR=$PWD/.uv-cache make worker-smoke` passed.
- 2026-03-27T12:45:00+09:00: Reused the existing workspace service and startup-repair seams, then made managed run workspaces explicit with an in-workspace marker so stale cleanup and startup repair only remove directories created by the app and preserve unmanaged regular directories under the configured workspace root.
- 2026-03-27T12:45:00+09:00: Added integration and CLI recovery coverage for the managed-workspace marker path and for the claimed unmanaged-directory preservation behavior, updated the CLI/product docs to state that cleanup only touches managed run workspaces, and reran `UV_CACHE_DIR=$PWD/.uv-cache make verify` plus `UV_CACHE_DIR=$PWD/.uv-cache make worker-smoke` successfully.
- 2026-03-26T17:44:27.281Z: automatically promoted after deterministic checks and evaluator approval.
