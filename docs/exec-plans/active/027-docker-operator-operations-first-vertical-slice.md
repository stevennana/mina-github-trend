# Docker and operator operations: First Vertical Slice

```json taskmeta
{
  "id": "027-docker-operator-operations-first-vertical-slice",
  "title": "Docker and operator operations: First Vertical Slice",
  "order": 27,
  "status": "queued",
  "next_task_on_success": "028-docker-operator-operations-acceptance-and-edge-coverage",
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/CLI_SURFACE.md",
    "docs/product-specs/docker-operator-operations.md"
  ],
  "required_commands": [
    "make verify",
    "make worker-smoke"
  ],
  "required_files": [],
  "human_review_triggers": [
    "The task broadens into unrelated feature work.",
    "The deterministic checks do not actually prove the claimed behavior."
  ]
}
```

## Objective

Implement the first promotion-ready docker and operator operations slice.

## Scope

- provide a Dockerfile and a Compose path that run the same foreground daemon entrypoint
- mount persistent state, artifacts, workspaces, socket/runtime files, and logs outside the image
- document operator commands for build, start, logs, status, and stop in Docker
- keep `doctor`, `worker-smoke`, and logged runtime behavior meaningful inside and outside containers

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned docker and operator operations slices outside this task

## Exit criteria

1. the container can start with mounted volumes and reach the same daemon CLI surface
2. operator documentation matches the actual image and Compose contract
3. The task's required checks pass.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the docker and operator operations behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
