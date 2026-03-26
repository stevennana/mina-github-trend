from __future__ import annotations

import hashlib
import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

DEFAULT_CONFIG_PATH = Path("config/mghtrend.toml")


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _env_bool(value: str | None, *, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _prune_none(payload: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, dict):
            nested = _prune_none(value)
            if nested:
                cleaned[key] = nested
        elif value is not None:
            cleaned[key] = value
    return cleaned


class ServiceConfig(BaseModel):
    data_dir: Path = Path("data")
    logs_dir: Path = Path("logs")
    runtime_dir: Path = Path("runtime")
    artifacts_dir: Path = Path("artifacts")
    workspace_root: Path = Path("workspaces")
    timezone: str = "UTC"
    database_name: str = "mghtrend.db"


class ScheduleConfig(BaseModel):
    cron: str = "0 */6 * * *"
    run_on_start: bool = False
    overlap_policy: str = "skip"


class GithubConfig(BaseModel):
    trending_url: str = "https://github.com/trending"
    request_timeout_sec: int = 20
    since: str = "daily"


class AnalysisConfig(BaseModel):
    post_language: str = "en"
    max_files: int = 40
    max_file_bytes: int = 65536
    max_total_input_bytes: int = 1048576
    static_analysis_only: bool = True


class RuntimeConfig(BaseModel):
    log_level: str = "INFO"
    heartbeat_seconds: float = 1.0
    stale_workspace_hours: int = 12


class PublisherConfig(BaseModel):
    enabled: bool = True
    dry_run: bool = False
    publish_by_default: bool = False
    timeout_sec: int = 30
    max_retries: int = 3
    site_url: str | None = None
    api_key: str | None = None


class LlmConfig(BaseModel):
    base: str | None = None
    token: str | None = None
    model: str | None = None


class Settings(BaseModel):
    config_path: Path = DEFAULT_CONFIG_PATH
    app_name: str = "mina-github-trend"
    service: ServiceConfig = Field(default_factory=ServiceConfig)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    github: GithubConfig = Field(default_factory=GithubConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    publisher: PublisherConfig = Field(default_factory=PublisherConfig)
    llm: LlmConfig = Field(default_factory=LlmConfig)

    @property
    def database_path(self) -> Path:
        return self.service.data_dir / self.service.database_name

    def ensure_runtime_dirs(self) -> None:
        self.service.data_dir.mkdir(parents=True, exist_ok=True)
        self.service.logs_dir.mkdir(parents=True, exist_ok=True)
        self.service.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.service.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.service.workspace_root.mkdir(parents=True, exist_ok=True)

    @property
    def socket_path(self) -> Path:
        candidate = self.service.runtime_dir / "mghtrend.sock"
        if len(str(candidate)) <= 90:
            return candidate
        digest = hashlib.sha1(str(self.service.runtime_dir).encode("utf-8")).hexdigest()[:12]
        return Path.cwd() / f".mghtrend-{digest}.sock"

    @property
    def pid_file(self) -> Path:
        return self.service.runtime_dir / "mghtrend.pid"

    @property
    def heartbeat_file(self) -> Path:
        return self.service.runtime_dir / "mghtrend.heartbeat"

    def redacted_dict(self) -> dict[str, Any]:
        payload = self.model_dump(mode="json")
        payload["publisher"]["api_key"] = "***REDACTED***" if self.publisher.api_key else None
        payload["llm"]["token"] = "***REDACTED***" if self.llm.token else None
        payload["config_path"] = str(self.config_path)
        return payload


def default_config_text() -> str:
    return """[service]
data_dir = "data"
logs_dir = "logs"
runtime_dir = "runtime"
artifacts_dir = "artifacts"
workspace_root = "workspaces"
timezone = "UTC"
database_name = "mghtrend.db"

[schedule]
cron = "0 */6 * * *"
run_on_start = false
overlap_policy = "skip"

[github]
trending_url = "https://github.com/trending"
request_timeout_sec = 20
since = "daily"

[analysis]
post_language = "en"
max_files = 40
max_file_bytes = 65536
max_total_input_bytes = 1048576
static_analysis_only = true

[runtime]
log_level = "INFO"
heartbeat_seconds = 1.0
stale_workspace_hours = 12

[publisher]
enabled = true
dry_run = false
publish_by_default = false
timeout_sec = 30
max_retries = 3
"""


def ensure_regular_config_file(config_path: Path, *, allow_missing: bool = False) -> None:
    if config_path.exists() and config_path.is_dir():
        raise IsADirectoryError(
            f"Expected a TOML file at {config_path}, but found a directory. "
            "Remove it and recreate the file with "
            "`cp config/mghtrend.toml.example config/mghtrend.toml` "
            "or `uv run mghtrend init --config config/mghtrend.toml`."
        )
    if not allow_missing and not config_path.exists():
        raise FileNotFoundError(
            f"Expected a TOML file at {config_path}. "
            "Create it with `cp config/mghtrend.toml.example config/mghtrend.toml` "
            "or `uv run mghtrend init --config config/mghtrend.toml`."
        )


def _load_file_payload(config_path: Path) -> dict[str, Any]:
    if config_path.exists() and config_path.is_dir():
        raise IsADirectoryError(
            f"Expected a TOML file at {config_path}, but found a directory."
        )
    if not config_path.exists():
        return {}
    return tomllib.loads(config_path.read_text(encoding="utf-8"))


def load_settings(config_path: Path | None = None) -> Settings:
    resolved_config_path = config_path or Path(os.getenv("MGHTREND_CONFIG", DEFAULT_CONFIG_PATH))
    file_payload = _load_file_payload(resolved_config_path)
    publisher_dry_run_default = bool(file_payload.get("publisher", {}).get("dry_run", False))
    env_payload: dict[str, Any] = {
        "runtime": {
            "log_level": os.getenv("MGHTREND_LOG_LEVEL"),
        },
        "publisher": {
            "site_url": os.getenv("SITE_URL"),
            "api_key": os.getenv("API_KEY"),
            "dry_run": _env_bool(
                os.getenv("MGHTREND_DRY_RUN"),
                default=publisher_dry_run_default,
            ),
        },
        "llm": {
            "base": os.getenv("LLM_BASE"),
            "token": os.getenv("TOKEN"),
            "model": os.getenv("MODEL"),
        },
    }
    env_path_overrides = {
        "service": {
            "data_dir": os.getenv("MGHTREND_DATA_DIR"),
            "logs_dir": os.getenv("MGHTREND_LOGS_DIR"),
            "runtime_dir": os.getenv("MGHTREND_RUNTIME_DIR"),
            "artifacts_dir": os.getenv("MGHTREND_ARTIFACTS_DIR"),
            "workspace_root": os.getenv("MGHTREND_WORKSPACE_ROOT"),
            "timezone": os.getenv("MGHTREND_TIMEZONE"),
        },
        "schedule": {
            "cron": os.getenv("MGHTREND_CRON"),
        },
    }
    env_payload = _deep_merge(env_payload, env_path_overrides)
    env_payload = _prune_none(env_payload)
    merged = _deep_merge(file_payload, env_payload)
    return Settings.model_validate({"config_path": resolved_config_path, **merged})
