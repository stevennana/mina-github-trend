# RELIABILITY.md

## Purpose
Define the reliability expectations and failure-handling rules for mina-github-trend.

## Core Reliability Rules
- never run overlapping repository-processing jobs
- keep the daemon alive after recoverable step failures
- always attempt workspace cleanup in a `finally` path
- reconcile stale workspaces and incomplete runtime state on startup
- retain enough step and error context for operators to diagnose failures from CLI surfaces

## Verification
- `make verify` must cover parser, selection, config, and mocked integration behavior
- `make worker-smoke` must prove the daemon can boot persistent state and process a minimal scoped action
- CLI E2E tests must cover start/status/current/stop and trigger dry-run behavior
- integration tests must cover stale workspace cleanup and retry cooldown persistence

## Runtime Startup Contract
If the app depends on persistent runtime state, document how runtime preparation happens and how `make worker-smoke` proves the real worker path actually works.

## Operator Logging
Document how `make worker-logged` writes operator-visible logs into `logs/`, which environment variable controls the log level, and which levels are supported for manual debugging.

## Test Strategy
Document which behaviors are protected by unit tests, which flows require integration or CLI E2E coverage, and which command failures block task promotion.
When tests cover subtle or business-critical behavior, capture why those tests exist so future loops do not weaken them casually.
If a user-visible behavior depends on an outside resource such as AI or a third-party service, require CLI E2E coverage before promotion.

## Known Gaps
Document any reliability gaps, operational caveats, or deferred safeguards directly in this file instead of leaving them implicit.

## Environment-Specific Verification Blockers
If the direct operator path passes but the current sandboxed or wrapped runner still fails, record that separately from normal product bugs and escalate it explicitly instead of hiding it inside generic “not done” wording.
