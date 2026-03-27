# Hardening and maintenance

```json taskmeta
{
  "id": "029-hardening-and-maintenance",
  "title": "Hardening and maintenance",
  "order": 29,
  "status": "active",
  "next_task_on_success": null,
  "prompt_docs": [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/QUALITY_SCORE.md",
    "docs/RELIABILITY.md",
    "docs/SECURITY.md"
  ],
  "required_commands": [
    "make verify",
    "make worker-smoke"
  ],
  "required_files": [
    "scripts/ralph/README.md"
  ],
  "human_review_triggers": [
    "The task expands into broad feature work.",
    "Reliability or security docs do not match the actual code."
  ]
}
```

## Objective

Close the reliability, security, and automation gaps after the mina-github-trend feature slices land.

## Scope

- reconcile docs and implementation drift
- keep the deterministic checks healthy
- record remaining debt explicitly

## Out of scope

- major new product features
- unrelated infrastructure expansion

## Exit criteria

1. `make verify` passes.
2. `make worker-smoke` passes.
3. Reliability and security docs match the implementation.
4. Remaining debt is explicit.

## Required checks

- make verify
- make worker-smoke

## Evaluator notes

Promote only when the repository is ready for longer unattended Ralph-loop runs under the current task contract.
Do not promote if the production-style startup path still fails for normal repo reasons such as missing runtime preparation.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T23:24:00.170Z: restored as current task after 028-docker-operator-operations-acceptance-and-edge-coverage promotion.
- 2026-03-27T14:09:03+0900: Reused the existing runtime, workspace cleanup, config redaction, publisher payload, and Ralph harness implementation instead of widening scope, then reconciled `README.md`, `docs/QUALITY_SCORE.md`, `docs/RELIABILITY.md`, and `docs/SECURITY.md` with the shipped behavior and recorded the remaining bounded debt explicitly.
- 2026-03-27T14:09:03+0900: Added `tests/unit/test_hardening_docs_contract.py` so deterministic checks now pin the current runtime/security/operator doc contract, and reran `UV_CACHE_DIR=$PWD/.uv-cache make verify` plus `UV_CACHE_DIR=$PWD/.uv-cache make worker-smoke`; both passed.
