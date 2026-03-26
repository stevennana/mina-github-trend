from __future__ import annotations

from pathlib import Path

import pytest

from mghtrend.config import ensure_regular_config_file, load_settings


def test_load_settings_merges_toml_and_env(monkeypatch, tmp_path) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
        [service]
        data_dir = "custom-data"

        [runtime]
        log_level = "DEBUG"
        """,
        encoding="utf-8",
    )
    monkeypatch.setenv("SITE_URL", "https://notes.example.com")
    monkeypatch.setenv("API_KEY", "secret-key")
    monkeypatch.setenv("LLM_BASE", "https://llm.example.com/v1")
    monkeypatch.setenv("TOKEN", "secret-token")
    monkeypatch.setenv("MODEL", "gpt-test")
    monkeypatch.setenv("MGHTREND_LOG_LEVEL", "WARNING")

    settings = load_settings(config_path)

    assert settings.service.data_dir == Path("custom-data")
    assert settings.runtime.log_level == "WARNING"
    assert settings.publisher.site_url == "https://notes.example.com"
    assert settings.redacted_dict()["publisher"]["api_key"] == "***REDACTED***"
    assert settings.redacted_dict()["llm"]["token"] == "***REDACTED***"


def test_ensure_regular_config_file_rejects_directory(tmp_path) -> None:
    config_dir = tmp_path / "config.toml"
    config_dir.mkdir()

    with pytest.raises(IsADirectoryError):
        ensure_regular_config_file(config_dir)
