from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _required_str(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if value is None:
        raise KeyError(key)
    return str(value)


def _optional_str(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    return str(value) if value is not None else None


def _optional_bool(payload: dict[str, Any], key: str) -> bool | None:
    value = payload.get(key)
    return bool(value) if value is not None else None


@dataclass(slots=True)
class MinakeepPublicationRequest:
    title: str
    markdown: str
    is_published: bool | None = None

    def to_payload(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "title": self.title,
            "markdown": self.markdown,
        }
        if self.is_published is not None:
            payload["isPublished"] = self.is_published
        return payload


@dataclass(slots=True)
class PublishedMinakeepNote:
    note_id: str
    owner_url: str
    public_url: str | None = None
    is_published: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "note_id": self.note_id,
            "owner_url": self.owner_url,
            "public_url": self.public_url,
            "is_published": self.is_published,
        }

    @classmethod
    def from_api_payload(cls, payload: dict[str, Any]) -> PublishedMinakeepNote:
        note = payload.get("note")
        if not isinstance(note, dict):
            raise ValueError("Minakeep API response must include a note object.")
        return cls(
            note_id=_required_str(note, "id"),
            owner_url=_required_str(payload, "ownerUrl"),
            public_url=_optional_str(payload, "publicUrl"),
            is_published=_optional_bool(note, "isPublished"),
        )
