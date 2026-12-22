"""12-factor configuration via Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

EnvName = Literal["local", "staging", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    hookline_env: EnvName = Field(default="local", alias="HOOKLINE_ENV")
    database_url: str = Field(
        default="sqlite:///./data/hookline.db",
        alias="DATABASE_URL",
    )
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000",
        alias="CORS_ORIGINS",
    )
    api_auth_token: str | None = Field(default=None, alias="API_AUTH_TOKEN")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    storage_dir: Path = Field(default=Path("./data"), alias="STORAGE_DIR")
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")

    # Optional live integrations
    youtube_api_key: str | None = Field(default=None, alias="YOUTUBE_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    quivr_base_url: str | None = Field(default=None, alias="QUIVR_BASE_URL")
    quivr_api_key: str | None = Field(default=None, alias="QUIVR_API_KEY")
    agent_reach_bin: str = Field(default="agent-reach", alias="AGENT_REACH_BIN")
    whisper_model: str = Field(default="base", alias="WHISPER_MODEL")

    # YouTube Analytics OAuth (documented stub — not required to run)
    youtube_analytics_client_id: str | None = Field(
        default=None, alias="YOUTUBE_ANALYTICS_CLIENT_ID"
    )
    youtube_analytics_client_secret: str | None = Field(
        default=None, alias="YOUTUBE_ANALYTICS_CLIENT_SECRET"
    )
    youtube_analytics_refresh_token: str | None = Field(
        default=None, alias="YOUTUBE_ANALYTICS_REFRESH_TOKEN"
    )

    @field_validator("storage_dir", mode="before")
    @classmethod
    def _pathify(cls, value: str | Path) -> Path:
        return Path(value)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def auth_required(self) -> bool:
        if self.api_auth_token:
            return True
        return self.hookline_env in ("staging", "production")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def ensure_dirs(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        if self.is_sqlite:
            db_path = self.database_url.replace("sqlite:///", "", 1)
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
