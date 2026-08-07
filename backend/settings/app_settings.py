from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.scrapers.platforms import DEFAULT_PLATFORM_IDS

WEB_PLATFORM_IDS: tuple[str, ...] = DEFAULT_PLATFORM_IDS
NATIVE_PLATFORM_IDS: tuple[str, ...] = ("linkedin", "twitter", "reddit")

SECRET_FIELDS = frozenset(
    {"exa_api_key", "jina_api_key", "nvidia_api_key", "openai_api_key"}
)


@dataclass
class AppSettings:
    exa_api_key: str = ""
    jina_api_key: str = ""
    nvidia_api_key: str = ""
    openai_api_key: str = ""
    llm_provider: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    blocked_companies: str = ""
    summariser_enabled: bool | None = None
    summariser_provider: str = ""
    summariser_model: str = ""
    summariser_base_url: str = ""
    allow_keychain_platforms: bool | None = None
    web_platforms: dict[str, bool] = field(default_factory=dict)
    linkedin_enabled: bool = False
    twitter_enabled: bool = False
    reddit_enabled: bool = False
    careers_boards: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self, *, mask_secrets: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
            "llm_base_url": self.llm_base_url,
            "blocked_companies": self.blocked_companies,
            "summariser_enabled": self.summariser_enabled,
            "summariser_provider": self.summariser_provider,
            "summariser_model": self.summariser_model,
            "summariser_base_url": self.summariser_base_url,
            "allow_keychain_platforms": self.allow_keychain_platforms,
            "web_platforms": dict(self.web_platforms),
            "linkedin_enabled": self.linkedin_enabled,
            "twitter_enabled": self.twitter_enabled,
            "reddit_enabled": self.reddit_enabled,
            "careers_boards": list(self.careers_boards),
        }
        for key in SECRET_FIELDS:
            val = getattr(self, key)
            if mask_secrets:
                data[key] = _mask_secret(val)
                data[f"{key}_configured"] = bool(val)
            else:
                data[key] = val
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        web = data.get("web_platforms") or {}
        if not isinstance(web, dict):
            web = {}
        return cls(
            exa_api_key=str(data.get("exa_api_key") or ""),
            jina_api_key=str(data.get("jina_api_key") or ""),
            nvidia_api_key=str(data.get("nvidia_api_key") or ""),
            openai_api_key=str(data.get("openai_api_key") or ""),
            llm_provider=str(data.get("llm_provider") or ""),
            llm_model=str(data.get("llm_model") or ""),
            llm_base_url=str(data.get("llm_base_url") or ""),
            blocked_companies=str(data.get("blocked_companies") or ""),
            summariser_enabled=(
                data["summariser_enabled"]
                if "summariser_enabled" in data and data["summariser_enabled"] is not None
                else None
            ),
            summariser_provider=str(data.get("summariser_provider") or ""),
            summariser_model=str(data.get("summariser_model") or ""),
            summariser_base_url=str(data.get("summariser_base_url") or ""),
            allow_keychain_platforms=(
                data["allow_keychain_platforms"]
                if "allow_keychain_platforms" in data
                and data["allow_keychain_platforms"] is not None
                else None
            ),
            web_platforms={str(k): bool(v) for k, v in web.items()},
            linkedin_enabled=bool(data.get("linkedin_enabled", False)),
            twitter_enabled=bool(data.get("twitter_enabled", False)),
            reddit_enabled=bool(data.get("reddit_enabled", False)),
            careers_boards=_parse_careers_boards(data.get("careers_boards")),
        )

    def enabled_platform_ids(self, env_platforms: list[str]) -> list[str]:
        has_ui = (
            bool(self.web_platforms)
            or self.linkedin_enabled
            or self.twitter_enabled
            or self.reddit_enabled
        )
        if not has_ui:
            return env_platforms

        enabled: list[str] = []
        for pid in WEB_PLATFORM_IDS:
            if self.web_platforms.get(pid, pid in env_platforms):
                enabled.append(pid)
        if self.linkedin_enabled:
            enabled.append("linkedin")
        if self.twitter_enabled:
            enabled.append("twitter")
        if self.reddit_enabled:
            enabled.append("reddit")
        return enabled


class AppSettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return AppSettings.from_dict(data if isinstance(data, dict) else {})
        except (json.JSONDecodeError, OSError):
            return AppSettings()

    def save(self, state: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 4:
        return "****"
    return f"{'*' * (len(value) - 4)}{value[-4:]}"


def _parse_careers_boards(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    boards: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        token = str(item.get("token") or "").strip()
        if not token:
            continue
        boards.append(
            {
                "vendor": str(item.get("vendor") or "greenhouse"),
                "token": token,
                "label": str(item.get("label") or token),
            }
        )
    return boards


def merge_app_settings(base: dict[str, Any], app: AppSettings) -> dict[str, Any]:
    merged = dict(base)
    for key in (
        "exa_api_key",
        "jina_api_key",
        "nvidia_api_key",
        "openai_api_key",
        "llm_provider",
        "llm_model",
        "llm_base_url",
        "blocked_companies",
        "summariser_provider",
        "summariser_model",
        "summariser_base_url",
    ):
        val = getattr(app, key)
        if val:
            merged[key] = val
    if app.summariser_enabled is not None:
        merged["summariser_enabled"] = app.summariser_enabled
    if app.allow_keychain_platforms is not None:
        merged["allow_keychain_platforms"] = app.allow_keychain_platforms
    return merged
