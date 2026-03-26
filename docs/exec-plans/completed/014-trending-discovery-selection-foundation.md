# Trending discovery and candidate selection: Foundation

```json taskmeta
{
  "id": "014-trending-discovery-selection-foundation",
  "title": "Trending discovery and candidate selection: Foundation",
  "order": 14,
  "status": "completed",
  "next_task_on_success": "015-trending-discovery-selection-first-vertical-slice",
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
  ],
  "completed_at": "2026-03-26T16:16:48.584Z"
}
```

## Objective

Prepare the minimum foundation needed to deliver the first trending discovery and candidate selection slice without broadening into the full feature.

## Scope

- establish the minimum implementation and repo wiring needed for the first trending discovery and candidate selection slice
- prepare the repo contracts, docs, and checks needed to deliver the first trending discovery and candidate selection path safely

## Out of scope

- unrelated feature fronts
- future product expansion beyond this feature
- other planned trending discovery and candidate selection slices outside this task

## Exit criteria

1. The minimum enabling work for the first trending discovery and candidate selection slice is in place.
2. The task's required checks pass.

## Required checks

- make verify

## Evaluator notes

Promote only when the minimum enabling work for trending discovery and candidate selection is actually in place.
Promote only when the trending discovery and candidate selection behavior works end-to-end in substance.

## Progress log

- Start here. Append timestamped progress notes as work lands.
- Note when existing partial implementations were found and reused instead of replaced.
- 2026-03-26T15:37:07.867Z: restored as current task after 013-daemon-lifecycle-control-plane-acceptance-and-edge-coverage promotion.
- 2026-03-27 09:22 KST: Confirmed the repository had no existing discovery/selection implementation beyond config placeholders and reused the current runtime/store foundation instead of replacing it.
- 2026-03-27 09:22 KST: Added the minimum discovery foundation in `src/mghtrend/domain/discovery.py`, `src/mghtrend/application/discovery.py`, and `src/mghtrend/infrastructure/sqlite_store.py`: repository candidate/history contracts, a reusable selection service that suppresses already introduced repositories, and a `repositories` SQLite table with observation/introduction persistence for the next slice to build on.
- 2026-03-27 09:22 KST: Added focused unit/integration coverage for repository observation persistence and introduced-repository suppression, and updated `docs/generated/db-schema.md` so the repository contract is documented alongside the task progress.
- 2026-03-27 10:14 KST: Reused the existing `DiscoverySelectionService` and SQLite store instead of replacing them, adding an `observe_and_select` orchestration path plus daemon trigger wiring that accepts deterministic candidate input and records real selection runs rather than returning the old “not implemented” placeholder.
- 2026-03-27 10:14 KST: Added end-to-end proof for the foundation slice with a SQLite-backed integration flow that persists observations across repeated selections and suppresses an introduced repository on the second pass, plus a worker-level integration that exercises the daemon trigger foundation path and verifies selected-run history persistence.
- 2026-03-27 10:35 KST: Closed the remaining evaluator gap by reusing the existing CLI and daemon socket path instead of adding new wiring, with a deterministic CLI E2E that runs `mghtrend trigger --dry-run --candidates-file ...` against a running daemon and verifies both the accepted selection response and the persisted operator-visible history/status result.
- 2026-03-27 10:52 KST: Hardened the existing control-plane abstraction for restricted environments by keeping Unix sockets as the normal path and falling back inside `control_socket.py` when local listeners are denied, which allowed the new daemon-backed `trigger --candidates-file` CLI E2E to pass here without changing higher-level CLI/worker contracts; `make verify` passed after the proof landed.
- 2026-03-26T16:16:48.584Z: automatically promoted after deterministic checks and evaluator approval.
