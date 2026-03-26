from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from mghtrend.domain.discovery import (
    DEFAULT_RETRY_COOLDOWN_HOURS,
    RepositoryRecord,
    TrendingCandidate,
    calculate_retry_after,
)
from mghtrend.domain.runtime import RunRecord, RuntimeSnapshot


class SqliteStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS runtime_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    trigger_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    selected_repo TEXT,
                    selected_rank INTEGER,
                    note_path TEXT,
                    published_note_id TEXT,
                    published_owner_url TEXT,
                    published_public_url TEXT,
                    error_message TEXT
                );

                CREATE TABLE IF NOT EXISTS repositories (
                    full_name TEXT PRIMARY KEY,
                    repo_url TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    last_seen_rank INTEGER NOT NULL,
                    introduced_at TEXT,
                    retry_after TEXT,
                    last_published_run_id TEXT,
                    last_published_note_id TEXT,
                    last_published_owner_url TEXT,
                    last_published_public_url TEXT
                );
                """
            )
            run_columns = {
                str(row["name"]) for row in connection.execute("PRAGMA table_info(runs)").fetchall()
            }
            if "published_note_id" not in run_columns:
                connection.execute("ALTER TABLE runs ADD COLUMN published_note_id TEXT")
            if "published_owner_url" not in run_columns:
                connection.execute("ALTER TABLE runs ADD COLUMN published_owner_url TEXT")
            if "published_public_url" not in run_columns:
                connection.execute("ALTER TABLE runs ADD COLUMN published_public_url TEXT")
            repository_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(repositories)").fetchall()
            }
            if "retry_after" not in repository_columns:
                connection.execute("ALTER TABLE repositories ADD COLUMN retry_after TEXT")
            if "last_published_run_id" not in repository_columns:
                connection.execute("ALTER TABLE repositories ADD COLUMN last_published_run_id TEXT")
            if "last_published_note_id" not in repository_columns:
                connection.execute(
                    "ALTER TABLE repositories ADD COLUMN last_published_note_id TEXT"
                )
            if "last_published_owner_url" not in repository_columns:
                connection.execute(
                    "ALTER TABLE repositories ADD COLUMN last_published_owner_url TEXT"
                )
            if "last_published_public_url" not in repository_columns:
                connection.execute(
                    "ALTER TABLE repositories ADD COLUMN last_published_public_url TEXT"
                )

    def load_snapshot(self) -> RuntimeSnapshot:
        self.ensure_schema()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM runtime_state WHERE key = ?",
                ("runtime_snapshot",),
            ).fetchone()
        if row is None:
            return RuntimeSnapshot()
        payload = json.loads(str(row["value"]))
        return RuntimeSnapshot.from_dict(payload)

    def save_snapshot(self, snapshot: RuntimeSnapshot) -> None:
        self.ensure_schema()
        payload = json.dumps(snapshot.to_dict(), ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO runtime_state (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                ("runtime_snapshot", payload),
            )

    def append_run(self, run: RunRecord) -> None:
        self.ensure_schema()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO runs (
                    run_id,
                    trigger_type,
                    status,
                    started_at,
                    ended_at,
                    selected_repo,
                    selected_rank,
                    note_path,
                    published_note_id,
                    published_owner_url,
                    published_public_url,
                    error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.trigger_type,
                    run.status,
                    run.started_at,
                    run.ended_at,
                    run.selected_repo,
                    run.selected_rank,
                    run.note_path,
                    run.published_note_id,
                    run.published_owner_url,
                    run.published_public_url,
                    run.error_message,
                ),
            )

    def list_runs(self, *, limit: int = 20, repo: str | None = None) -> list[RunRecord]:
        self.ensure_schema()
        query = """
            SELECT
                run_id,
                trigger_type,
                status,
                started_at,
                ended_at,
                selected_repo,
                selected_rank,
                note_path,
                published_note_id,
                published_owner_url,
                published_public_url,
                error_message
            FROM runs
        """
        params: list[object] = []
        if repo is not None:
            query += " WHERE selected_repo = ?"
            params.append(repo)
        query += " ORDER BY started_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [
            RunRecord(
                run_id=str(row["run_id"]),
                trigger_type=str(row["trigger_type"]),
                status=str(row["status"]),
                started_at=str(row["started_at"]),
                ended_at=str(row["ended_at"]) if row["ended_at"] is not None else None,
                selected_repo=(
                    str(row["selected_repo"]) if row["selected_repo"] is not None else None
                ),
                selected_rank=(
                    int(row["selected_rank"]) if row["selected_rank"] is not None else None
                ),
                note_path=str(row["note_path"]) if row["note_path"] is not None else None,
                published_note_id=(
                    str(row["published_note_id"])
                    if row["published_note_id"] is not None
                    else None
                ),
                published_owner_url=(
                    str(row["published_owner_url"])
                    if row["published_owner_url"] is not None
                    else None
                ),
                published_public_url=(
                    str(row["published_public_url"])
                    if row["published_public_url"] is not None
                    else None
                ),
                error_message=(
                    str(row["error_message"]) if row["error_message"] is not None else None
                ),
            )
            for row in rows
        ]

    def upsert_repository_observation(
        self,
        candidate: TrendingCandidate,
        *,
        seen_at: str,
    ) -> RepositoryRecord:
        self.ensure_schema()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO repositories (
                    full_name,
                    repo_url,
                    first_seen_at,
                    last_seen_at,
                    last_seen_rank,
                    introduced_at
                ) VALUES (?, ?, ?, ?, ?, NULL)
                ON CONFLICT(full_name) DO UPDATE SET
                    repo_url = excluded.repo_url,
                    last_seen_at = excluded.last_seen_at,
                    last_seen_rank = excluded.last_seen_rank
                """,
                (
                    candidate.full_name,
                    candidate.repo_url,
                    seen_at,
                    seen_at,
                    candidate.rank,
                ),
            )
            row = connection.execute(
                """
                SELECT
                    full_name,
                    repo_url,
                    first_seen_at,
                    last_seen_at,
                    last_seen_rank,
                    introduced_at,
                    retry_after,
                    last_published_run_id,
                    last_published_note_id,
                    last_published_owner_url,
                    last_published_public_url
                FROM repositories
                WHERE full_name = ?
                """,
                (candidate.full_name,),
            ).fetchone()
        if row is None:  # pragma: no cover - defensive
            raise LookupError(f"Repository observation was not persisted for {candidate.full_name}")
        return RepositoryRecord(
            full_name=str(row["full_name"]),
            repo_url=str(row["repo_url"]),
            first_seen_at=str(row["first_seen_at"]),
            last_seen_at=str(row["last_seen_at"]),
            last_seen_rank=int(row["last_seen_rank"]),
            introduced_at=str(row["introduced_at"]) if row["introduced_at"] is not None else None,
            retry_after=str(row["retry_after"]) if row["retry_after"] is not None else None,
            last_published_run_id=(
                str(row["last_published_run_id"])
                if row["last_published_run_id"] is not None
                else None
            ),
            last_published_note_id=(
                str(row["last_published_note_id"])
                if row["last_published_note_id"] is not None
                else None
            ),
            last_published_owner_url=(
                str(row["last_published_owner_url"])
                if row["last_published_owner_url"] is not None
                else None
            ),
            last_published_public_url=(
                str(row["last_published_public_url"])
                if row["last_published_public_url"] is not None
                else None
            ),
        )

    def mark_repository_introduced(
        self,
        full_name: str,
        *,
        introduced_at: str,
        run_id: str | None = None,
        note_id: str | None = None,
        owner_url: str | None = None,
        public_url: str | None = None,
    ) -> None:
        self.ensure_schema()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE repositories
                SET introduced_at = ?,
                    last_published_run_id = ?,
                    last_published_note_id = ?,
                    last_published_owner_url = ?,
                    last_published_public_url = ?
                WHERE full_name = ?
                """,
                (introduced_at, run_id, note_id, owner_url, public_url, full_name),
            )
        if cursor.rowcount == 0:
            raise LookupError(f"Repository must be observed before introduction: {full_name}")

    def get_repository(self, full_name: str) -> RepositoryRecord | None:
        self.ensure_schema()
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    full_name,
                    repo_url,
                    first_seen_at,
                    last_seen_at,
                    last_seen_rank,
                    introduced_at,
                    retry_after,
                    last_published_run_id,
                    last_published_note_id,
                    last_published_owner_url,
                    last_published_public_url
                FROM repositories
                WHERE full_name = ?
                """,
                (full_name,),
            ).fetchone()
        if row is None:
            return None
        return RepositoryRecord(
            full_name=str(row["full_name"]),
            repo_url=str(row["repo_url"]),
            first_seen_at=str(row["first_seen_at"]),
            last_seen_at=str(row["last_seen_at"]),
            last_seen_rank=int(row["last_seen_rank"]),
            introduced_at=str(row["introduced_at"]) if row["introduced_at"] is not None else None,
            retry_after=str(row["retry_after"]) if row["retry_after"] is not None else None,
            last_published_run_id=(
                str(row["last_published_run_id"])
                if row["last_published_run_id"] is not None
                else None
            ),
            last_published_note_id=(
                str(row["last_published_note_id"])
                if row["last_published_note_id"] is not None
                else None
            ),
            last_published_owner_url=(
                str(row["last_published_owner_url"])
                if row["last_published_owner_url"] is not None
                else None
            ),
            last_published_public_url=(
                str(row["last_published_public_url"])
                if row["last_published_public_url"] is not None
                else None
            ),
        )

    def list_introduced_repositories(self) -> set[str]:
        self.ensure_schema()
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT full_name
                FROM repositories
                WHERE introduced_at IS NOT NULL
                """
            ).fetchall()
        return {str(row["full_name"]) for row in rows}

    def mark_repository_retry_cooldown(
        self,
        full_name: str,
        *,
        failed_at: str,
        cooldown_hours: int = DEFAULT_RETRY_COOLDOWN_HOURS,
    ) -> str:
        self.ensure_schema()
        retry_after = calculate_retry_after(failed_at, cooldown_hours=cooldown_hours)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE repositories
                SET retry_after = ?
                WHERE full_name = ?
                """,
                (retry_after, full_name),
            )
        if cursor.rowcount == 0:
            raise LookupError(f"Repository must be observed before retry cooldown: {full_name}")
        return retry_after

    def list_retry_suppressed_repositories(self, *, as_of: str) -> set[str]:
        self.ensure_schema()
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT full_name
                FROM repositories
                WHERE retry_after IS NOT NULL AND retry_after > ?
                """,
                (as_of,),
            ).fetchall()
        return {str(row["full_name"]) for row in rows}
