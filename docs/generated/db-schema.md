# Generated DB Schema

Bootstrap foundation schema lives in SQLite and currently includes:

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
- `error_message` text nullable

## `repositories`

- `full_name` text primary key
- `repo_url` text
- `first_seen_at` text
- `last_seen_at` text
- `last_seen_rank` integer
- `introduced_at` text nullable

This foundation table tracks discovery/selection history early enough for ranking and duplicate suppression, while later publication slices can extend repository history with note metadata.
