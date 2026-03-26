# Generated DB Schema

Current SQLite schema includes:

## `runtime_state`

- `key` text primary key
- `value` JSON payload string

Used for the persisted daemon snapshot, including PID, current step, next run, last error, and socket path.

## `runs`

- `run_id` text primary key
- `trigger_type` text
- `status` text
- `started_at` text
- `ended_at` text nullable
- `selected_repo` text nullable
- `selected_rank` integer nullable
- `note_path` text nullable
- `published_note_id` text nullable
- `published_owner_url` text nullable
- `published_public_url` text nullable
- `error_message` text nullable

This table stores retained note paths today and is now wired for the first Minakeep publication slice to persist note ids plus owner/public URLs in run history without another schema change.

## `repositories`

- `full_name` text primary key
- `repo_url` text
- `first_seen_at` text
- `last_seen_at` text
- `last_seen_rank` integer
- `introduced_at` text nullable
- `retry_after` text nullable
- `last_published_run_id` text nullable
- `last_published_note_id` text nullable
- `last_published_owner_url` text nullable
- `last_published_public_url` text nullable

This table tracks discovery/selection history, duplicate suppression, persisted retry cooldown state, and now the minimum publication metadata needed to mark successful introductions without reworking repository history later.
