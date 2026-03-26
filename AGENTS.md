# AGENTS.md

## Purpose
mina-github-trend is a a Python daemon and Rich CLI that turns GitHub Trending repositories into evidence-based Markdown notes for Minakeep.

This repository is optimized for agent-legible development and a Ralph-style task-promotion loop.

## Read Order
Before changing code or plans, read these files in order:

1. `ARCHITECTURE.md`
2. `docs/PRODUCT_SENSE.md`
3. `docs/design-docs/core-beliefs.md`
4. `docs/product-specs/index.md`
5. `docs/CLI_SURFACE.md`
6. `docs/PLANS.md`
7. active plans in `docs/exec-plans/active/`

## Scope Guardrails
### In scope for v1
- long-running single-process daemon with foreground and background modes
- cron-like schedule with timezone support and manual trigger support
- GitHub Trending repository discovery, ranked selection, and duplicate prevention
- shallow clone, static-only repository inspection, and deterministic cleanup
- OpenAI-compatible analysis and semi-structured Markdown generation in English by default
- Minakeep note publishing through the documented external note API, private by default
- Rich operator CLI for lifecycle, status, logs, current activity, history, doctor, and config inspection
- SQLite-backed runtime, repository, run, and publication history
- retained local note artifacts for dry-runs and real runs
- Dockerfile and Compose path for amd64/arm64 Linux and macOS-hosted Docker workflows

### Explicitly out of scope for v1
- GitHub Trending developers mode
- processing multiple repositories in one run
- executing cloned code, installing dependencies, or sandboxed runtime evaluation
- browser automation or GitHub API enrichment in v1
- a web dashboard, multi-tenant operation, or distributed workers
- committing real API keys, site URLs, or other secrets into tracked files

## Validation Strategy
Use layered checks:
- unit tests for domain rules
- integration tests for repository/runtime boundaries where needed
- small CLI E2E coverage for the required flows only

Promotion is blocked when required checks fail. Required commands in active task contracts are hard gates, not suggestions.
While iterating, prefer the smallest targeted check for the code you just changed. Use the full required command set before considering the task done.
If a feature depends on an outside resource such as AI or another remote service, keep it in the required CLI E2E flows before allowing promotion.
For manual process inspection, prefer `make worker-logged` and set `LOG_LEVEL` intentionally instead of relying only on ephemeral terminal output.

### Required E2E flows
- `mghtrend init` plus `mghtrend validate-config` on a fresh workspace
- daemon lifecycle over the Unix socket control plane: `start`, `status`, `current`, `stop`
- `mghtrend trigger --dry-run` producing a local retained artifact and no publication record
- manual success path using mocked GitHub, LLM, and Minakeep integrations
- publishing failure path with retry exhaustion and preserved daemon health
- forced-stop recovery with stale workspace cleanup on next startup

## Search Discipline
- Search the codebase before concluding that a thing is unimplemented.
- Prefer multiple targeted searches over one broad assumption.
- If you find a partial implementation, adapt or complete it instead of duplicating it blindly.

## Documentation Discipline
- If behavior changes, update the related spec or design doc in the same cycle.
- Prefer small, executable plans over vague TODOs.
- When a repeated mistake appears, first document it; if it keeps recurring, promote it into tests or lint rules.
- Keep the documented test strategy current; do not leave promotion gates implied.
- When adding or editing tests, explain what behavior the test protects if that intent would otherwise be easy to lose.

## Optional Companion Skills
- If the customer allows them and they are installed, consider relevant companion skills before planning or implementation.
- Good candidates include `clean-architecture` for boundaries, packaging/release skills for installable CLIs, Typer/Rich CLI UX skills for command and terminal design, config/secrets skills for settings policy, testing/observability skills for CLI and logging coverage, and worker-ops skills for `systemd` supervision.

## Done Definition
- docs, scaffold, and Ralph loop stay aligned
- required Make targets pass for the shipped slice
- `make worker-smoke` proves the runtime can boot with persistent state
- active tasks remain narrow and promotion-safe
- secrets stay out of tracked files and operator-visible output
