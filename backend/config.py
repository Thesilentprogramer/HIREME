from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    anthropic_api_key: str = ""
    scrape_interval_minutes: int = 60
    source_platforms: str = "wellfound"
    exa_api_key: str = ""
    jina_api_key: str = ""

    target_roles: str = "Software Engineer,Backend Engineer,SDE-2"
    target_locations: str = "Bangalore,Remote"
    max_seniority_years: int = 8
    follow_up_days: int = 7
    blocked_companies: str = ""

    summariser_provider: str = "local"  # local | noop | claude
    summariser_enabled: bool = True
    summariser_model: str = "facebook/bart-large-cnn"

    data_dir: Path = Field(
        default_factory=lambda: Path.home() / ".job-intelligence-os"
    )
    sidecar_host: str = "127.0.0.1"
    sidecar_port: int = 8472

    @property
    def db_path(self) -> Path:
        return self.data_dir / "db.sqlite"

    @property
    def platforms(self) -> list[str]:
        return [p.strip() for p in self.source_platforms.split(",") if p.strip()]

    @property
    def roles(self) -> list[str]:
        return [r.strip() for r in self.target_roles.split(",") if r.strip()]

    @property
    def locations(self) -> list[str]:
        return [loc.strip() for loc in self.target_locations.split(",") if loc.strip()]

    @property
    def blocklist(self) -> set[str]:
        return {c.strip().lower() for c in self.blocked_companies.split(",") if c.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
