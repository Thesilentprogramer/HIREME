from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

JINA_READER_URL = "https://r.jina.ai"


class JinaReader:
    """Fetch page text via Jina Reader — replaces broken agent-reach read CLI."""

    def __init__(self, *, jina_api_key: str = "", timeout: float = 90.0) -> None:
        self.jina_api_key = jina_api_key.strip()
        self.timeout = timeout

    async def read(self, url: str) -> str:
        if not url.startswith("http"):
            return ""
        headers: dict[str, str] = {"Accept": "text/plain"}
        if self.jina_api_key:
            headers["Authorization"] = f"Bearer {self.jina_api_key}"

        target = f"{JINA_READER_URL}/{quote(url, safe=':/?#&=%')}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                resp = await client.get(target, headers=headers)
                resp.raise_for_status()
                return resp.text.strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Jina read failed for %s: %s", url, exc)
            return ""
