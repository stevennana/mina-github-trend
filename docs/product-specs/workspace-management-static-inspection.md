# Workspace management and static repository inspection

## Goal
Create and clean run-scoped workspaces safely while collecting structured repository evidence without executing any cloned code.

## Trigger / Entry
A selected repository moves into clone and inspection steps.

## User-Visible Behavior
- create run-scoped workspace directories under the configured workspace root and mark them as managed run workspaces
- clone repositories shallowly with depth 1 and record clone timing and outcome
- select README, manifests, tree summary, and representative source files as evidence
- avoid executing code, installing dependencies, or reading repo-provided secrets
- ignore symlinked repository files and directories so evidence stays inside the cloned tree
- delete managed run workspaces on success, failure, and daemon startup repair

## Validation
- a successful or failed run leaves no workspace behind
- inspection gathers structured evidence from the intended file classes only
- cleanup logic stays constrained to the configured workspace root
- stale cleanup and startup repair only remove managed run workspaces and skip unmanaged or symlinked entries under the workspace root
