from __future__ import annotations

from mghtrend.domain.publication import MinakeepPublicationRequest, PublishedMinakeepNote


def test_minakeep_publication_request_omits_is_published_when_private_default() -> None:
    request = MinakeepPublicationRequest(
        title="Example title",
        markdown="# Example\n",
    )

    assert request.to_payload() == {
        "title": "Example title",
        "markdown": "# Example\n",
    }


def test_minakeep_publication_request_includes_is_published_only_when_set() -> None:
    request = MinakeepPublicationRequest(
        title="Example title",
        markdown="# Example\n",
        is_published=True,
    )

    assert request.to_payload() == {
        "title": "Example title",
        "markdown": "# Example\n",
        "isPublished": True,
    }


def test_published_minakeep_note_parses_success_payload_fields_used_by_the_app() -> None:
    published = PublishedMinakeepNote.from_api_payload(
        {
            "note": {
                "id": "note-123",
                "title": "Example title",
                "slug": "example-title",
                "isPublished": False,
            },
            "ownerUrl": "https://notes.example.com/@owner/note-123",
            "publicUrl": None,
        }
    )

    assert published.note_id == "note-123"
    assert published.owner_url == "https://notes.example.com/@owner/note-123"
    assert published.public_url is None
    assert published.is_published is False
