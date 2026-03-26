# SECURITY.md

## Purpose
Define the security posture for mina-github-trend's current shipped slice.

## Core Security Rules
- treat cloned repositories and fetched HTML as untrusted input
- never execute cloned code, install dependencies, or source repo-provided env files
- constrain deletion to configured workspace roots and managed artifact paths
- reject unsupported fields when building the Minakeep publisher payload

## Secrets and Config
- keep `LLM_BASE`, `TOKEN`, `MODEL`, `API_KEY`, and `SITE_URL` out of tracked files
- redact secrets and auth headers from logs, CLI output, and persisted artifacts
- document development-time examples without embedding real production values in code or sample config
- load secrets from env at runtime through the configuration layer

## Public Surfaces
- the operator CLI
- the Unix domain socket used only for local daemon control
- outbound requests to GitHub Trending, the configured LLM endpoint, and the configured Minakeep instance
- the retained Markdown artifacts and rotated log files under configured directories

## Verification
- unit and integration tests should cover path sanitization and cleanup boundaries
- config and CLI tests should prove secrets are redacted in operator-facing output
- publisher tests should assert the exact allowed Minakeep request body shape
- workspace tests should prove cleanup never escapes the configured root
