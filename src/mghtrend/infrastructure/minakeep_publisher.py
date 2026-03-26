from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast
from urllib import error, request
from urllib.parse import unquote, urljoin, urlparse

from mghtrend.config import Settings
from mghtrend.domain.publication import MinakeepPublicationRequest, PublishedMinakeepNote


def _publication_url(site_url: str) -> str:
    return urljoin(site_url.rstrip("/") + "/", "api/open/notes")


def _fixture_path(site_url: str) -> Path:
    parsed = urlparse(site_url)
    if parsed.scheme != "file":
        raise ValueError("Minakeep fixture mode requires a file:// URL.")
    return Path(unquote(parsed.path))


class MinakeepPublisher:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def publish(self, request_payload: MinakeepPublicationRequest) -> PublishedMinakeepNote:
        site_url = self.settings.publisher.site_url
        api_key = self.settings.publisher.api_key
        if not site_url or not api_key:
            raise ValueError("SITE_URL and API_KEY must be configured before publication runs.")
        if site_url.startswith("file://"):
            return self._publish_from_fixture(site_url, request_payload)

        body = json.dumps(request_payload.to_payload()).encode("utf-8")
        http_request = request.Request(
            _publication_url(site_url),
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-API-Key": api_key,
            },
            method="POST",
        )
        try:
            with request.urlopen(
                http_request,
                timeout=self.settings.publisher.timeout_sec,
            ) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Minakeep request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Minakeep request failed: {exc.reason}") from exc

        if not isinstance(payload, dict):
            raise ValueError("Minakeep response must be a JSON object.")
        return PublishedMinakeepNote.from_api_payload(payload)

    def _publish_from_fixture(
        self,
        site_url: str,
        request_payload: MinakeepPublicationRequest,
    ) -> PublishedMinakeepNote:
        fixture_path = _fixture_path(site_url)
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        if not isinstance(fixture, dict):
            raise ValueError("Minakeep fixture file must contain a JSON object.")

        responses = fixture.get("responses")
        if not isinstance(responses, list) or not responses:
            raise ValueError("Minakeep fixture file must contain at least one queued response.")

        requests_log = fixture.setdefault("requests", [])
        if not isinstance(requests_log, list):
            raise ValueError("Minakeep fixture file requests field must be a JSON array.")
        requests_log.append(
            {
                "path": "/api/open/notes",
                "api_key_supplied": bool(self.settings.publisher.api_key),
                "payload": request_payload.to_payload(),
            }
        )

        response_payload = responses.pop(0)
        fixture_path.write_text(
            json.dumps(fixture, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        if not isinstance(response_payload, dict):
            raise ValueError("Minakeep fixture responses must be JSON objects.")
        fixture_error = response_payload.get("fixture_error")
        if fixture_error is not None:
            raise RuntimeError(str(fixture_error))
        return PublishedMinakeepNote.from_api_payload(cast(dict[str, Any], response_payload))
