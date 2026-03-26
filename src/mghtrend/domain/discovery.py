from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any

DEFAULT_RETRY_COOLDOWN_HOURS = 24


def _required_str(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if value is None:
        raise KeyError(key)
    return str(value)


def _optional_str(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    return str(value) if value is not None else None


def _required_int(payload: dict[str, Any], key: str) -> int:
    value = payload.get(key)
    if value is None:
        raise KeyError(key)
    return int(value)


@dataclass(slots=True)
class TrendingCandidate:
    full_name: str
    repo_url: str
    rank: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TrendingCandidate:
        return cls(
            full_name=_required_str(payload, "full_name"),
            repo_url=_required_str(payload, "repo_url"),
            rank=_required_int(payload, "rank"),
        )


@dataclass(slots=True)
class RepositoryRecord:
    full_name: str
    repo_url: str
    first_seen_at: str
    last_seen_at: str
    last_seen_rank: int
    introduced_at: str | None = None
    retry_after: str | None = None
    last_published_run_id: str | None = None
    last_published_note_id: str | None = None
    last_published_owner_url: str | None = None
    last_published_public_url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> RepositoryRecord:
        return cls(
            full_name=_required_str(payload, "full_name"),
            repo_url=_required_str(payload, "repo_url"),
            first_seen_at=_required_str(payload, "first_seen_at"),
            last_seen_at=_required_str(payload, "last_seen_at"),
            last_seen_rank=_required_int(payload, "last_seen_rank"),
            introduced_at=_optional_str(payload, "introduced_at"),
            retry_after=_optional_str(payload, "retry_after"),
            last_published_run_id=_optional_str(payload, "last_published_run_id"),
            last_published_note_id=_optional_str(payload, "last_published_note_id"),
            last_published_owner_url=_optional_str(payload, "last_published_owner_url"),
            last_published_public_url=_optional_str(payload, "last_published_public_url"),
        )


@dataclass(slots=True)
class SelectionDecision:
    selected: TrendingCandidate | None
    skipped_full_names: tuple[str, ...]
    reason: str


@dataclass(slots=True)
class TrendingFetchMetadata:
    requested_url: str
    final_url: str
    fetched_at: str
    status_code: int
    content_type: str | None
    content_length: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class TrendingPage:
    metadata: TrendingFetchMetadata
    html: str


class TrendingParseError(ValueError):
    """Raised when the GitHub Trending page does not contain parseable repository rows."""


def calculate_retry_after(
    failed_at: str,
    *,
    cooldown_hours: int = DEFAULT_RETRY_COOLDOWN_HOURS,
) -> str:
    if cooldown_hours < 0:
        raise ValueError("cooldown_hours must be non-negative")
    return (datetime.fromisoformat(failed_at) + timedelta(hours=cooldown_hours)).isoformat()
