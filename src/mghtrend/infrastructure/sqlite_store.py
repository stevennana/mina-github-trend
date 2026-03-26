from __future__ import annotations

import json
import sqlite3
from pathlib import Path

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
                    error_message TEXT
                );
                """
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
                    error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                error_message=(
                    str(row["error_message"]) if row["error_message"] is not None else None
                ),
            )
            for row in rows
        ]
