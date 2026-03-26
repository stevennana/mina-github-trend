# System Shape

## Purpose
Capture the project-specific design constraints for mina-github-trend that are too detailed for `ARCHITECTURE.md` but too stable to leave implicit.

## Current Decisions
- a Typer + Rich CLI process handles operator commands and foreground runs
- a long-lived daemon process owns the scheduler, runtime loop, and one-at-a-time execution lock
- a Unix domain socket handles local lifecycle and status commands for the background daemon
- SQLite persists runs, repositories, runtime state, and publication metadata
- a workspace manager owns per-run clone directories and guaranteed cleanup
- analysis and publishing are adapter-based so mocked tests and live smoke checks share the same application flow
