# Product Specs Index

## Purpose
This directory contains user-facing behavior specs.
If a UI or API behavior is visible to users, it should be defined here before implementation drifts.

## Current Spec Set
| Spec | Status | Scope |
|---|---|---|
| `daemon-lifecycle-control-plane.md` | confirmed | background and foreground runtime, Unix socket control, lifecycle commands, and runtime state |
| `trending-discovery-selection.md` | confirmed | GitHub Trending fetch, HTML parsing, ranked candidates, duplicate prevention, and retry cooldown |
| `workspace-management-static-inspection.md` | confirmed | run-scoped workspaces, shallow cloning, evidence gathering, and guaranteed cleanup |
| `editorial-generation-retained-artifacts.md` | confirmed | OpenAI-compatible analysis, semi-structured Markdown generation, output validation, and artifact retention |
| `minakeep-publishing-run-history.md` | confirmed | private-default note creation, publication metadata, dry-run parity, and repository/run persistence |
| `docker-operator-operations.md` | confirmed | Dockerfile, Compose workflow, mounted runtime paths, logs, doctor checks, and operator-facing commands |

## Editing Rule
When product behavior changes:
1. update the relevant spec
2. update the affected design or architecture docs if needed
3. only then adjust implementation plans
