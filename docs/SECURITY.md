# SECURITY.md

## Purpose
Define the security posture for mina-github-trend's current shipped slice.

## Core Security Rules
- treat cloned repositories and fetched HTML as untrusted input
- never execute cloned code, install dependencies, or source repo-provided env files
- only inspect static files selected by the evidence collector, and skip symlinked files, binary files, ignored dependency/build directories, and secret-like filenames such as `.env`, `.npmrc`, `.pypirc`, `id_rsa`, `id_dsa`, and `.env.*`
- constrain deletion to the configured workspace root and to app-managed run workspaces marked by the repository's managed-workspace marker
- reject unsupported fields when building the Minakeep publisher payload; only `title`, `markdown`, and optional `isPublished` are emitted

## Secrets and Config
- keep `LLM_BASE`, `TOKEN`, `MODEL`, `API_KEY`, and `SITE_URL` out of tracked files
- load secrets from env at runtime through the configuration layer
- redact secrets from CLI-visible config output; `show-config` masks the LLM token and publisher API key
- fixture-backed request logs record booleans such as `token_supplied` and `api_key_supplied` instead of raw secret values
- document development-time examples without embedding real production values in code or sample config

## Public Surfaces
- the operator CLI
- the local daemon control plane, which prefers a Unix domain socket and falls back to loopback TCP or file transport only when the environment blocks the socket path
- outbound requests to GitHub Trending, the configured LLM endpoint, and the configured Minakeep instance
- the retained Markdown artifacts, retained JSON metadata, SQLite database, and rotated log files under configured directories

## Verification
- unit and integration tests should cover path sanitization and cleanup boundaries
- config and CLI tests should prove secrets are redacted in operator-facing output
- publisher tests should assert the exact allowed Minakeep request body shape
- workspace tests should prove cleanup never escapes the configured root

## Known Gaps
- Repository evidence filtering is filename/symlink/binary based, not content-classification based; sensitive text committed under ordinary filenames can still flow into retained artifacts or generated notes.
- The local control plane is intentionally local-only but not separately authenticated; protection relies on host account boundaries plus runtime-path permissions.
- Outbound endpoints are operator-configured and use system-default TLS behavior; there is no hostname allowlist or certificate pinning layer yet.
