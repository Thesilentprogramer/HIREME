from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

EXA_SEARCH_URL = "https://api.exa.ai/search"
JINA_SEARCH_URL = "https://s.jina.ai"


class WebSearchClient:
    """Exa direct API with Jina search fallback — Agent-Reach v1.5 has no search CLI."""

    def __init__(
        self,
        *,
        exa_api_key: str = "",
        jina_api_key: str = "",
        timeout: float = 60.0,
    ) -> None:
        self.exa_api_key = exa_api_key.strip()
        self.jina_api_key = jina_api_key.strip()
        self.timeout = timeout

    async def search(
        self,
        query: str,
        *,
        domains: list[str] | None = None,
        num_results: int = 10,
    ) -> list[dict[str, Any]]:
        if self.exa_api_key:
            results = await self._search_exa(query, domains=domains, num_results=num_results)
            if results:
                return results
        return await self._search_jina(query, domains=domains, num_results=num_results)

    async def _search_exa(
        self,
        query: str,
        *,
        domains: list[str] | None,
        num_results: int,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "query": query,
            "numResults": min(num_results, 20),
            "type": "auto",
            "contents": {"text": {"maxCharacters": 4000}},
        }
        if domains:
            payload["includeDomains"] = domains

        headers = {
            "x-api-key": self.exa_api_key,
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(EXA_SEARCH_URL, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Exa search failed: %s", exc)
            return []

        items: list[dict[str, Any]] = []
        for row in data.get("results") or []:
            if not isinstance(row, dict):
                continue
            url = row.get("url") or ""
            if not url:
                continue
            items.append(
                {
                    "url": url,
                    "title": row.get("title") or "",
                    "snippet": row.get("text") or row.get("snippet") or "",
                    "description": row.get("text") or row.get("snippet") or "",
                }
            )
        return items

    async def _search_jina(
        self,
        query: str,
        *,
        domains: list[str] | None,
        num_results: int,
    ) -> list[dict[str, Any]]:
        q = query
        # Avoid duplicate site: clauses (platforms already put site: in query_template)
        if domains and "site:" not in query.lower():
            site_clause = " OR ".join(f"site:{d}" for d in domains[:3])
            q = f"{query} ({site_clause})"
        # Jina rejects very long / noisy queries with 422
        if len(q) > 180:
            q = q[:180].rsplit(" ", 1)[0]

        headers: dict[str, str] = {"Accept": "application/json"}
        if self.jina_api_key:
            headers["Authorization"] = f"Bearer {self.jina_api_key}"

        url = f"{JINA_SEARCH_URL}/{quote(q, safe='')}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                text = resp.text
        except Exception as exc:  # noqa: BLE001
            logger.warning("Jina search failed: %s", exc)
            return []

        return _parse_jina_search(text, limit=num_results)


def _parse_jina_search(text: str, *, limit: int) -> list[dict[str, Any]]:
    """Parse Jina search markdown/JSON into result dicts."""
    text = text.strip()
    if not text:
        return []

    items: list[dict[str, Any]] = []
    # Markdown links: [title](url)
    for match in re.finditer(r"\[([^\]]+)\]\((https?://[^)]+)\)", text):
        title, url = match.group(1), match.group(2)
        snippet_start = match.end()
        snippet_end = text.find("\n[", snippet_start)
        snippet = text[snippet_start : snippet_end if snippet_end != -1 else snippet_start + 400]
        snippet = re.sub(r"\s+", " ", snippet).strip()[:500]
        items.append(
            {
                "url": url.rstrip(")"),
                "title": title.strip(),
                "snippet": snippet,
                "description": snippet,
            }
        )
        if len(items) >= limit:
            break

    if items:
        return items

    # Bare URLs fallback
    for url in re.findall(r"https?://[^\s)\]\">]+", text)[:limit]:
        items.append({"url": url, "title": url, "snippet": "", "description": ""})
    return items
