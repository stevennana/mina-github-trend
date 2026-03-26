from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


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
        )


@dataclass(slots=True)
class SelectionDecision:
    selected: TrendingCandidate | None
    skipped_full_names: tuple[str, ...]
    reason: str

