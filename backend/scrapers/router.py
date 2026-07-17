from __future__ import annotations

import logging
from typing import Iterable

from backend.config import Settings
from backend.scrapers.ports import PlatformScraper
from backend.scrapers.wellfound import WellfoundScraper

logger = logging.getLogger(__name__)


class SourceRouter:
    """Selects and runs enabled PlatformScraper adapters."""

    def __init__(self, scrapers: dict[str, PlatformScraper]) -> None:
        self._scrapers = scrapers

    @classmethod
    def from_settings(cls, settings: Settings) -> SourceRouter:
        registry: dict[str, PlatformScraper] = {
            "wellfound": WellfoundScraper(
                exa_api_key=settings.exa_api_key,
                jina_api_key=settings.jina_api_key,
            ),
        }
        enabled = {name: registry[name] for name in settings.platforms if name in registry}
        return cls(enabled)

    @property
    def platforms(self) -> list[str]:
        return list(self._scrapers.keys())

    async def search_all(
        self,
        keywords: list[str],
        location: str,
        platforms: Iterable[str] | None = None,
    ) -> list[dict]:
        targets = list(platforms) if platforms is not None else self.platforms
        results: list[dict] = []
        for name in targets:
            scraper = self._scrapers.get(name)
            if scraper is None:
                logger.warning("unknown platform skipped: %s", name)
                continue
            try:
                batch = await scraper.search(keywords, location)
                results.extend(batch)
            except Exception as exc:  # noqa: BLE001
                logger.warning("%s scrape failed: %s", name, exc)
                continue
        return results
