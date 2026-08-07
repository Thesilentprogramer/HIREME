from __future__ import annotations

import logging
from typing import Any, Iterable

from backend.config import Settings
from backend.scrapers.agent_reach import CliAgentReachClient
from backend.scrapers.platforms import KEYCHAIN_PLATFORMS, resolve_platforms
from backend.scrapers.ports import AgentReachClient, DoctorStatus

logger = logging.getLogger(__name__)


class SourceRouter:
    """Runs Agent-Reach searches for enabled platforms from the config map."""

    def __init__(
        self,
        client: AgentReachClient,
        platform_ids: list[str],
        *,
        doctor: DoctorStatus | None = None,
        allow_keychain: bool = False,
    ) -> None:
        self._client = client
        self._platform_ids = platform_ids
        self._doctor = doctor
        self._allow_keychain = allow_keychain

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        client: AgentReachClient | None = None,
        doctor: DoctorStatus | None = None,
    ) -> SourceRouter:
        return cls(
            client or CliAgentReachClient(),
            settings.platforms,
            doctor=doctor,
            allow_keychain=settings.allow_keychain_platforms,
        )

    @property
    def platforms(self) -> list[str]:
        return list(self._platform_ids)

    async def search_all(
        self,
        keywords: list[str],
        location: str,
        platforms: Iterable[str] | None = None,
    ) -> list[dict[str, Any]]:
        ids = list(platforms) if platforms is not None else self._platform_ids
        configs = resolve_platforms(ids)
        results: list[dict[str, Any]] = []

        for cfg in configs:
            # Avoid repeated macOS Chrome Safe Storage prompts unless explicitly allowed
            if cfg.id in KEYCHAIN_PLATFORMS and not self._allow_keychain:
                logger.warning(
                    "skipping %s — needs Chrome keychain (set ALLOW_KEYCHAIN_PLATFORMS=true after Always Allow)",
                    cfg.id,
                )
                continue

            tool = cfg.agent_reach_tool
            if self._doctor and not self._doctor.is_channel_healthy(tool):
                if not self._doctor.is_channel_healthy(cfg.id):
                    logger.warning("skipping unhealthy platform: %s", cfg.id)
                    continue
            try:
                batch = await self._client.search(
                    cfg.id,
                    keywords,
                    location,
                    include_domains=list(cfg.include_domains),
                    query_template=cfg.query_template,
                )
                results.extend(batch)
            except Exception as exc:  # noqa: BLE001
                logger.warning("%s scrape failed: %s", cfg.id, exc)
                continue
        return results
