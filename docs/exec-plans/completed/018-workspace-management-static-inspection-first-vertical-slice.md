# Workspace management and static repository inspection: First Vertical Slice

```json taskmeta
{
  "id": "018-workspace-management-static-inspection-first-vertical-slice",
  "title": "Workspace management and static repository inspection: First Vertical Slice",
  "order": 18,
  "status": "completed",
  "next_task_on_success": "019-workspace-management-static-inspection-acceptance-and-edge-coverage",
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
  "completed_at": "2026-03-26T17:24:52.326Z"
}
```

## Objective

Implement the first promotion-ready workspace management and static repository inspection slice.

## Scope

- create run-scoped workspace directories under the configured workspace root
- clone repositories shallowly with depth 1 and record clone timing and outcome
- select README, manifests, tree summary, and representative source files as evidence
- avoid executing code, installing dependencies, or reading repo-provided secrets
- delete workspaces on success, failure, and daemon startup repair

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned workspace management and static repository inspection slices outside this task

## Exit criteria

1. a successful or failed run leaves no workspace behind
2. inspection gathers structured evidence from the intended file classes only
3. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the workspace management and static repository inspection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T17:06:30.878Z: restored as current task after 017-workspace-management-static-inspection-foundation promotion.
- 2026-03-26T17:10:47Z: Reused the existing run-scoped workspace creation, stale-workspace cleanup, shallow clone path, and worker inspection trigger instead of replacing them, then closed the slice gaps by adding structured clone metadata plus deterministic representative source-file evidence selection alongside the existing README/manifest/tree evidence flow.
- 2026-03-26T17:10:47Z: Tightened unit, integration, and worker-trigger coverage so the task now proves source-file evidence stays in the intended static file classes, clone success metadata is recorded, and successful inspection still leaves no workspace behind.
- 2026-03-27T09:25:00+09:00: Reused the existing workspace cleanup boundary instead of broadening it, then split startup repair from age-gated operator cleanup so daemon restart now removes fresh leftover run workspaces immediately while the manual `cleanup` command remains constrained by `stale_workspace_hours`.
- 2026-03-27T09:25:00+09:00: Added deterministic integration and CLI recovery coverage proving startup repair removes a just-abandoned workspace after a forced crash/restart rather than only deleting directories whose mtimes were artificially aged past the stale threshold.
- 2026-03-26T17:24:52.326Z: automatically promoted after deterministic checks and evaluator approval.
