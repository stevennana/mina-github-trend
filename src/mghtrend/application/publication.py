from __future__ import annotations

from typing import Protocol

from mghtrend.config import Settings
from mghtrend.domain.editorial import GeneratedEditorialNote
from mghtrend.domain.publication import MinakeepPublicationRequest, PublishedMinakeepNote
from mghtrend.infrastructure.minakeep_publisher import MinakeepPublisher


class NotePublisher(Protocol):
    def publish(self, request: MinakeepPublicationRequest) -> PublishedMinakeepNote: ...


class PublicationService:
    def __init__(
        self,
        settings: Settings,
        *,
        publisher: NotePublisher | None = None,
    ) -> None:
        self.settings = settings
        self.publisher = publisher or MinakeepPublisher(settings)

    def publish_note(self, note: GeneratedEditorialNote) -> PublishedMinakeepNote:
        request = MinakeepPublicationRequest(
            title=note.title,
            markdown=note.markdown_body,
            is_published=True if self.settings.publisher.publish_by_default else None,
        )
        attempts = max(1, self.settings.publisher.max_retries)
        last_error: Exception | None = None
        for _ in range(attempts):
            try:
                return self.publisher.publish(request)
            except Exception as exc:
                last_error = exc
        assert last_error is not None
        raise RuntimeError(
            f"Minakeep publication failed after {attempts} attempt(s): {last_error}"
        ) from last_error
