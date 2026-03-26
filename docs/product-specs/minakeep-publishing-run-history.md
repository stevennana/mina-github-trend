# Minakeep publishing and run history

## Goal
Publish generated notes to Minakeep through the documented external API, keep real runs private by default, and persist enough history to avoid duplicate introductions.

## Trigger / Entry
A validated note is ready for publication or local dry-run storage.

## User-Visible Behavior
- build a publisher request for `POST /api/open/notes` using `title`, `markdown`, and optional `isPublished` only
- read `API_KEY` and `SITE_URL` from the configuration layer without committing them to tracked files
- create private Minakeep notes by default on real runs and skip remote publication on dry-runs
- when publication is skipped for a dry-run, still retain the generated note artifact and persist a run-history row without published note metadata
- persist note id, owner URL, public URL, run metadata, repository history, and final errors
- mark repositories as introduced only after successful publication

## Validation
- successful publication records the repository as introduced
- failed publication does not mark the repository as introduced
- dry-runs preserve artifacts and run history without contacting the Minakeep API, even when publisher settings are otherwise valid
