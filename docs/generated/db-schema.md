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

The full repository and publication tables are intentionally left for queued feature tasks after bootstrap.
