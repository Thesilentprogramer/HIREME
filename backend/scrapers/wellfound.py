from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

import httpx

logger = logging.getLogger(__name__)


class WellfoundScraper:
    """Wellfound adapter: Exa search → Jina Reader fetch. Returns raw dicts only."""

    platform = "wellfound"

    def __init__(
        self,
        *,
        exa_api_key: str = "",
        jina_api_key: str = "",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.exa_api_key = exa_api_key
        self.jina_api_key = jina_api_key
        self._client = client

    async def search(self, keywords: list[str], location: str) -> list[dict]:
        query = " ".join(keywords) + f" {location} wellfound jobs"
        urls = await self._search_urls(query)
        results: list[dict] = []
        for url in urls:
            try:
                text = await self._fetch_via_jina(url)
                results.append(self._parse_listing(url, text))
            except Exception as exc:  # noqa: BLE001 — one bad URL must not kill the run
                logger.warning("wellfound fetch failed for %s: %s", url, exc)
        return results

    async def _search_urls(self, query: str) -> list[str]:
        if not self.exa_api_key:
            # Offline / no-key path: return empty; tests inject fixtures via monkeypatch
            logger.info("EXA_API_KEY not set; Wellfound search returns no URLs")
            return []

        client = self._client or httpx.AsyncClient(timeout=30.0)
        owns_client = self._client is None
        try:
            resp = await client.post(
                "https://api.exa.ai/search",
                headers={
                    "x-api-key": self.exa_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "query": query,
                    "num_results": 10,
                    "include_domains": ["wellfound.com", "angel.co"],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return [
                r["url"]
                for r in data.get("results", [])
                if isinstance(r, dict) and r.get("url")
            ]
        finally:
            if owns_client:
                await client.aclose()

    async def _fetch_via_jina(self, url: str) -> str:
        jina_url = f"https://r.jina.ai/{url}"
        headers: dict[str, str] = {}
        if self.jina_api_key:
            headers["Authorization"] = f"Bearer {self.jina_api_key}"

        client = self._client or httpx.AsyncClient(timeout=45.0)
        owns_client = self._client is None
        try:
            resp = await client.get(jina_url, headers=headers)
            resp.raise_for_status()
            return resp.text
        finally:
            if owns_client:
                await client.aclose()

    def _parse_listing(self, url: str, text: str) -> dict[str, Any]:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        title = lines[0] if lines else "Unknown role"
        company = "Unknown"
        for line in lines[:20]:
            m = re.search(r"(?:at|@)\s+([A-Z][\w\s&.-]+)", line)
            if m:
                company = m.group(1).strip()
                break
            if line.lower().startswith("company:"):
                company = line.split(":", 1)[1].strip()
                break

        location = None
        for line in lines[:40]:
            if re.search(r"\b(remote|bangalore|bengaluru|mumbai|hyderabad|delhi)\b", line, re.I):
                location = line
                break

        remote = bool(re.search(r"\bremote\b", text, re.I))
        return {
            "company": company,
            "role": title[:200],
            "source_platform": self.platform,
            "source_url": url,
            "url": url,
            "jd_raw": text,
            "description": text,
            "location": location,
            "remote": remote,
            "apply_url": url,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        }


def build_search_query(keywords: list[str], location: str) -> str:
    """Helper for tests / logging."""
    return quote_plus(" ".join(keywords) + f" {location} site:wellfound.com")
