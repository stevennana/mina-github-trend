from __future__ import annotations

import json
from pathlib import Path

import pytest

from mghtrend.application.publication import PublicationService
from mghtrend.config import load_settings
from mghtrend.domain.editorial import GeneratedEditorialNote
from mghtrend.domain.publication import MinakeepPublicationRequest, PublishedMinakeepNote
from mghtrend.infrastructure.minakeep_publisher import MinakeepPublisher


class FakePublisher:
    def __init__(self, *, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self.requests: list[dict[str, object]] = []

    def publish(self, request: MinakeepPublicationRequest) -> PublishedMinakeepNote:
        self.calls += 1
        self.requests.append(request.to_payload())
        if self.calls <= self.fail_times:
            raise RuntimeError(f"fixture failure {self.calls}")
        return PublishedMinakeepNote(
            note_id="note-123",
            owner_url="https://notes.example.com/@owner/note-123",
            public_url=None,
            is_published=False,
        )


def _note() -> GeneratedEditorialNote:
    return GeneratedEditorialNote(
        title="Fixture Repo Ships a Private Note",
        markdown_body="## What It Does\n\nBody",
        body_word_count=600,
    )


def test_publication_service_omits_is_published_for_private_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")
    settings = load_settings(config_path)
    publisher = FakePublisher()

    published = PublicationService(settings, publisher=publisher).publish_note(_note())

    assert published.note_id == "note-123"
    assert publisher.requests == [
        {
            "title": "Fixture Repo Ships a Private Note",
            "markdown": "## What It Does\n\nBody",
        }
    ]


def test_publication_service_includes_is_published_when_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")
    settings = load_settings(config_path)
    settings.publisher.publish_by_default = True
    publisher = FakePublisher()

    PublicationService(settings, publisher=publisher).publish_note(_note())

    assert publisher.requests == [
        {
            "title": "Fixture Repo Ships a Private Note",
            "markdown": "## What It Does\n\nBody",
            "isPublished": True,
        }
    ]


def test_publication_service_retries_until_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")
    settings = load_settings(config_path)
    settings.publisher.max_retries = 3
    publisher = FakePublisher(fail_times=2)

    published = PublicationService(settings, publisher=publisher).publish_note(_note())

    assert published.owner_url == "https://notes.example.com/@owner/note-123"
    assert publisher.calls == 3


def test_publication_service_reports_retry_exhaustion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")
    settings = load_settings(config_path)
    settings.publisher.max_retries = 3
    publisher = FakePublisher(fail_times=3)

    with pytest.raises(
        RuntimeError,
        match="Minakeep publication failed after 3 attempt\\(s\\): fixture failure 3",
    ):
        PublicationService(settings, publisher=publisher).publish_note(_note())

    assert publisher.calls == 3


def test_minakeep_publisher_fixture_logs_exact_request_shape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture_path = tmp_path / "minakeep-fixture.json"
    fixture_path.write_text(
        json.dumps(
            {
                "responses": [
                    {
                        "note": {
                            "id": "note-123",
                            "isPublished": True,
                        },
                        "ownerUrl": "https://notes.example.com/@owner/note-123",
                        "publicUrl": "https://notes.example.com/n/fixture-note",
                    }
                ],
                "requests": [],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    config_path = tmp_path / "config.toml"
    config_path.write_text("", encoding="utf-8")
    monkeypatch.setenv("SITE_URL", fixture_path.as_uri())
    monkeypatch.setenv("API_KEY", "secret-key")
    settings = load_settings(config_path)

    published = MinakeepPublisher(settings).publish(
        MinakeepPublicationRequest(
            title="Fixture Repo Ships a Public Note",
            markdown="## Body",
            is_published=True,
        )
    )

    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert published.public_url == "https://notes.example.com/n/fixture-note"
    assert fixture["requests"] == [
        {
            "path": "/api/open/notes",
            "api_key_supplied": True,
            "payload": {
                "title": "Fixture Repo Ships a Public Note",
                "markdown": "## Body",
                "isPublished": True,
            },
        }
    ]
