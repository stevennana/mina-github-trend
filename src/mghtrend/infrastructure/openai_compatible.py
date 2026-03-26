from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, request
from urllib.parse import unquote, urlparse

from mghtrend.config import Settings

DEFAULT_LLM_TIMEOUT_SEC = 30


@dataclass(slots=True)
class LlmJsonResponse:
    payload: dict[str, Any]


def _completion_url(base: str) -> str:
    trimmed = base.rstrip("/")
    if trimmed.endswith("/chat/completions"):
        return trimmed
    return f"{trimmed}/chat/completions"


def _fixture_path(base: str) -> Path:
    parsed = urlparse(base)
    if parsed.scheme != "file":
        raise ValueError("LLM fixture mode requires a file:// URL.")
    return Path(unquote(parsed.path))


def _extract_message_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("LLM response did not contain choices.")
    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        raise ValueError("LLM response choice was not an object.")
    message = first_choice.get("message")
    if not isinstance(message, dict):
        raise ValueError("LLM response choice did not contain a message object.")
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if not isinstance(item, dict):
                continue
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
        if parts:
            return "".join(parts)
    raise ValueError("LLM response did not contain a usable message content string.")


def _strip_code_fences(content: str) -> str:
    stripped = content.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


class OpenAiCompatibleClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def request_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LlmJsonResponse:
        if (
            not self.settings.llm.base
            or not self.settings.llm.token
            or not self.settings.llm.model
        ):
            raise ValueError("LLM_BASE, TOKEN, and MODEL must be configured before analysis runs.")
        if self.settings.llm.base.startswith("file://"):
            return self._request_json_from_fixture(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )

        payload = {
            "model": self.settings.llm.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        http_request = request.Request(
            _completion_url(self.settings.llm.base),
            data=body,
            headers={
                "Authorization": f"Bearer {self.settings.llm.token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with request.urlopen(http_request, timeout=DEFAULT_LLM_TIMEOUT_SEC) as response:
                response_payload = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"LLM request failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"LLM request failed: {exc.reason}") from exc

        content = _extract_message_content(response_payload)
        decoded = _strip_code_fences(content)
        try:
            parsed = json.loads(decoded)
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM response was not valid JSON: {decoded[:200]}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("LLM JSON response must be an object.")
        return LlmJsonResponse(payload=parsed)

    def _request_json_from_fixture(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LlmJsonResponse:
        fixture_path = _fixture_path(self.settings.llm.base or "")
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        if not isinstance(fixture, dict):
            raise ValueError("LLM fixture file must contain a JSON object.")

        responses = fixture.get("responses")
        if not isinstance(responses, list) or not responses:
            raise ValueError("LLM fixture file must contain at least one queued response.")

        requests_log = fixture.setdefault("requests", [])
        if not isinstance(requests_log, list):
            raise ValueError("LLM fixture file requests field must be a JSON array.")
        requests_log.append(
            {
                "model": self.settings.llm.model,
                "token_supplied": bool(self.settings.llm.token),
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
            }
        )
        payload = responses.pop(0)
        fixture_path.write_text(
            json.dumps(fixture, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        if not isinstance(payload, dict):
            raise ValueError("LLM fixture responses must be JSON objects.")
        return LlmJsonResponse(payload=payload)
