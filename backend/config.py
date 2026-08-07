from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.scrapers.platforms import DEFAULT_PLATFORM_IDS
from backend.settings.app_settings import AppSettings, AppSettingsStore, merge_app_settings


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    anthropic_api_key: str = ""
    scrape_interval_minutes: int = 60
    source_platforms: str = ",".join(DEFAULT_PLATFORM_IDS)
    exa_api_key: str = ""
    jina_api_key: str = ""

    target_roles: str = "Software Engineer,Backend Engineer,SDE-2"
    target_locations: str = "Bangalore,Remote"
    max_seniority_years: int = 8
    follow_up_days: int = 7
    blocked_companies: str = ""

    # SummariserPort — Ollama SmolLM (lazy on card open; not used on scrape)
    summariser_provider: str = "ollama"  # ollama | local | noop
    summariser_enabled: bool = True
    summariser_model: str = "smollm:1.7b"
    summariser_base_url: str = "http://127.0.0.1:11434/v1"

    # LlmPort — NVIDIA for enrichment
    llm_provider: str = "nvidia"  # nvidia | openai | groq | noop
    nvidia_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "meta/llama-3.1-8b-instruct"
    llm_base_url: str = "https://integrate.api.nvidia.com/v1"

    # LinkedIn/X/Reddit touch Chrome Safe Storage — off until user clicks Always Allow
    allow_keychain_platforms: bool = False

    # Gmail OAuth (direct API — not MCP)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://127.0.0.1:8472/oauth/google/callback"

    data_dir: Path = Field(
        default_factory=lambda: Path.home() / ".job-intelligence-os"
    )
    sidecar_host: str = "127.0.0.1"
    sidecar_port: int = 8472

    @property
    def db_path(self) -> Path:
        return self.data_dir / "db.sqlite"

    @property
    def onboarding_path(self) -> Path:
        return self.data_dir / "onboarding.json"

    @property
    def scheduler_path(self) -> Path:
        return self.data_dir / "scheduler.json"

    @property
    def app_settings_path(self) -> Path:
        return self.data_dir / "app_settings.json"

    @property
    def signals_state_path(self) -> Path:
        return self.data_dir / "signals_state.json"

    @property
    def platforms(self) -> list[str]:
        env_plats = [p.strip() for p in self.source_platforms.split(",") if p.strip()]
        app = AppSettingsStore(self.app_settings_path).load()
        return app.enabled_platform_ids(env_plats)

    @property
    def roles(self) -> list[str]:
        return [r.strip() for r in self.target_roles.split(",") if r.strip()]

    @property
    def locations(self) -> list[str]:
        return [loc.strip() for loc in self.target_locations.split(",") if loc.strip()]

    @property
    def gmail_token_path(self) -> Path:
        return self.data_dir / "gmail_tokens.json"

    @property
    def blocklist(self) -> set[str]:
        return {c.strip().lower() for c in self.blocked_companies.split(",") if c.strip()}


@lru_cache
def get_settings() -> Settings:
    return load_settings()


def load_settings() -> Settings:
    """Load env settings with UI overrides from app_settings.json."""
    base = Settings()
    app = AppSettingsStore(base.app_settings_path).load()
    merged = merge_app_settings(base.model_dump(), app)
    effective = Settings(**merged)
    return effective


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return load_settings()
