from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _optional_str(payload: dict[str, Any], key: str) -> str | None:
    return str(payload[key]) if payload.get(key) is not None else None


def _optional_int(payload: dict[str, Any], key: str) -> int | None:
    return int(payload[key]) if payload.get(key) is not None else None


@dataclass(slots=True)
class RuntimeSnapshot:
    status: str = "stopped"
    pid: int | None = None
    started_at: str | None = None
    current_step: str | None = None
    current_run_id: str | None = None
    current_repo: str | None = None
    next_run_at: str | None = None
    last_run_status: str | None = None
    last_error: str | None = None
    socket_path: str | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> RuntimeSnapshot:
        return cls(
            status=str(payload.get("status", "stopped")),
            pid=_optional_int(payload, "pid"),
            started_at=_optional_str(payload, "started_at"),
            current_step=_optional_str(payload, "current_step"),
            current_run_id=_optional_str(payload, "current_run_id"),
            current_repo=_optional_str(payload, "current_repo"),
            next_run_at=_optional_str(payload, "next_run_at"),
            last_run_status=_optional_str(payload, "last_run_status"),
            last_error=_optional_str(payload, "last_error"),
            socket_path=_optional_str(payload, "socket_path"),
            message=_optional_str(payload, "message"),
        )


@dataclass(slots=True)
class RunRecord:
    run_id: str
    trigger_type: str
    status: str
    started_at: str
    ended_at: str | None = None
    selected_repo: str | None = None
    selected_rank: int | None = None
    note_path: str | None = None
    published_note_id: str | None = None
    published_owner_url: str | None = None
    published_public_url: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> RunRecord:
        return cls(
            run_id=str(payload["run_id"]),
            trigger_type=str(payload["trigger_type"]),
            status=str(payload["status"]),
            started_at=str(payload["started_at"]),
            ended_at=_optional_str(payload, "ended_at"),
            selected_repo=_optional_str(payload, "selected_repo"),
            selected_rank=_optional_int(payload, "selected_rank"),
            note_path=_optional_str(payload, "note_path"),
            published_note_id=_optional_str(payload, "published_note_id"),
            published_owner_url=_optional_str(payload, "published_owner_url"),
            published_public_url=_optional_str(payload, "published_public_url"),
            error_message=_optional_str(payload, "error_message"),
        )
