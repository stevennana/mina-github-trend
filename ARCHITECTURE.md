# ARCHITECTURE.md

## Goal
Build mina-github-trend as an agent-legible codebase with strong boundaries, a short instruction surface, and enough extension seams to support future change without overbuilding v1.

## System Overview
mina-github-trend is a Python CLI and worker application with:
- a daemon runtime that schedules and coordinates one repository-processing run at a time
- a Rich CLI that manages lifecycle, diagnostics, and inspection commands
- persistent SQLite state for run history, repository history, runtime state, and publication metadata
- filesystem-backed artifacts, logs, and workspace directories under operator-controlled paths
- adapter boundaries for GitHub fetch/parse, LLM analysis, and Minakeep note publication

## Architectural Priorities
- keep domain and application logic independent from HTTP, subprocess, and filesystem adapters
- isolate background runtime control from operator presentation concerns
- make parser, selection, and editorial logic deterministic and directly testable
- keep Docker startup behavior equivalent to the foreground daemon path

## Layered Domain Model
Use a strict forward-only dependency shape inside each domain:

`Types -> Config -> Ports -> Services -> Adapters -> CLI/Worker`

## Primary Domains
### Runtime and scheduling
- daemon lifecycle state
- overlap prevention
- socket-based control plane

### Discovery and selection
- trending fetch metadata
- parsed repository candidates in ranked order
- retry cooldown and duplicate prevention

### Workspace and inspection
- per-run workspace creation
- shallow clone lifecycle
- evidence collection for README, manifests, and selected source files

### Editorial and publication
- structured repository analysis
- Markdown title/body generation
- Minakeep note publication and retained artifacts

## CLI / Worker Shape
### CLI
- lifecycle commands manage foreground and background daemon modes
- inspection commands show status, current activity, recent logs, and run/repository history
- config commands initialize, validate, and display effective settings with secret redaction
- manual trigger and cleanup commands expose the main operator interventions

### Worker
- the daemon owns the schedule loop and serializes execution with a single-run lock
- each run records step transitions and durations into persistent state
- graceful shutdown finishes or safely aborts the current step, cleans workspaces, and updates runtime state
- background control requests arrive over the Unix socket instead of ad hoc file polling alone

## Persistence Strategy
- SQLite stores `runs`, `repositories`, runtime key-value state, and optional step/event records
- generated Markdown artifacts and raw fetch snapshots live on disk under the data directory
- logs rotate under a dedicated logs directory and `make worker-logged` writes operator-visible files there
- workspaces are namespaced by run id and cleaned during run finalization and daemon startup repair

## Verification Shape
- unit tests cover parser, selection, validation, and pure domain/application rules
- integration tests cover SQLite, filesystem, workspace cleanup, and Unix socket interactions
- CLI E2E tests use Typer/CliRunner with mocked GitHub, LLM, and Minakeep adapters
- opt-in live smoke checks remain separate from promotion gates for real external services
- `make worker-smoke` is a required readiness proof because the app owns persistent runtime state
