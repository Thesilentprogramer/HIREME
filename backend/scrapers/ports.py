from __future__ import annotations

from typing import Protocol


class PlatformScraper(Protocol):
    platform: str

    async def search(self, keywords: list[str], location: str) -> list[dict]: ...
