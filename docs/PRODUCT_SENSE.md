# PRODUCT_SENSE.md

## One-Line Product Definition
mina-github-trend is a a Python daemon and Rich CLI that turns GitHub Trending repositories into evidence-based Markdown notes for Minakeep.

## Who It Is For
### Primary user
Operator / Maintainer running one deployment at a time on macOS, Linux, or Docker.

## User Problem
Operators need a low-touch service that repeatedly discovers notable GitHub Trending repositories, analyzes them without running untrusted code, and produces publishable Markdown notes while remaining easy to control, inspect, and recover.

## Why This Product Exists
The product replaces a manual repository scouting and summarization workflow with one deterministic daemon, one CLI, one persistent state store, and one publishing adapter that can later move into Docker without redesign.

## Product Principles
- static analysis only; never execute cloned repository code
- one repository per run, one daemon, one operator contract
- treat docs and deterministic checks as part of the product surface
- prefer explicit failure visibility and restart recovery over silent retries
- keep Docker behavior aligned with the host CLI contract

## Core Value in v1
- reliable unattended discovery and note generation for one trending repository per run
- operator-visible control and troubleshooting from the CLI alone
- conservative, evidence-based technical summaries instead of speculative content
- deterministic cleanup and persistent history that prevent duplicate introductions

## Non-Goals for v1
- GitHub Trending developers mode
- processing multiple repositories in one run
- executing cloned code, installing dependencies, or sandboxed runtime evaluation
- browser automation or GitHub API enrichment in v1
- a web dashboard, multi-tenant operation, or distributed workers
- committing real API keys, site URLs, or other secrets into tracked files

## v1 Success Signals
- the daemon can run for days without manual intervention beyond startup and normal maintenance
- already introduced repositories are not republished
- cloned workspaces are removed after both success and failure
- operators can diagnose current state and last failure from CLI output alone
- Docker and host installs share the same command and config model

## Product Risks
- GitHub Trending markup can drift and break parsing
- external LLM or Minakeep failures can create repeated retry pressure
- large repositories can exceed evidence or token budgets if file selection is weak
- background runtime coordination can become fragile if the socket/state contract drifts from CLI expectations
