from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from backend.scrapers.exa_fetch import WebSearchClient
from backend.scrapers.jina_read import JinaReader
from backend.scrapers.platforms import get_platform

logger = logging.getLogger(__name__)


class FetchClient:
    """Internet fetch via Exa/Jina. Agent-Reach CLI is install/doctor only."""

    def __init__(
        self,
        *,
        exa_api_key: str = "",
        jina_api_key: str = "",
    ) -> None:
        self._search = WebSearchClient(exa_api_key=exa_api_key, jina_api_key=jina_api_key)
        self._reader = JinaReader(jina_api_key=jina_api_key)

    async def search(
        self,
        platform: str,
        keywords: list[str],
        location: str,
        *,
        include_domains: list[str] | None = None,
        query_template: str | None = None,
    ) -> list[dict[str, Any]]:
        cfg = get_platform(platform)
        template = query_template or (cfg.query_template if cfg else "{keywords} {location}")
        domains = include_domains or list(cfg.include_domains if cfg else ())
        kw = " ".join(keywords)
        query = template.format(keywords=kw, location=location)

        hits = await self._search.search(query, domains=domains or None, num_results=15)
        results: list[dict[str, Any]] = []
        for item in hits:
            url = item.get("url") or ""
            if not url:
                continue
            jd = (
                item.get("description")
                or item.get("snippet")
                or item.get("text")
                or ""
            )
            company, role = _infer_company_role(item.get("title") or "", jd, url)
            results.append(
                {
                    "company": item.get("company") or company,
                    "role": item.get("role") or item.get("title") or role,
                    "source_platform": platform,
                    "source_url": url,
                    "url": url,
                    "jd_raw": jd,
                    "description": jd,
                    "location": item.get("location") or location,
                    "remote": "remote" in f"{jd} {location}".lower(),
                    "apply_url": url,
                    "salary_raw": item.get("salary"),
                    "scraped_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        return results

    async def read(self, url: str) -> str:
        return await self._reader.read(url)


def _infer_company_role(title: str, jd: str, url: str) -> tuple[str, str]:
    title = title.strip()
    if " at " in title.lower():
        parts = re_split_at(title)
        if parts:
            return parts[1], parts[0]
    if " - " in title:
        left, right = title.split(" - ", 1)
        if len(left) < 60:
            return right.strip() or "Unknown", left.strip() or "Role"
    if "wellfound.com" in url or "angel.co" in url:
        return _domain_slug(url), title or "Role"
    return "Unknown", title or "Role"


def re_split_at(title: str) -> tuple[str, str] | None:
    lower = title.lower()
    idx = lower.rfind(" at ")
    if idx == -1:
        return None
    role = title[:idx].strip()
    company = title[idx + 4 :].strip()
    return role, company


def _domain_slug(url: str) -> str:
    from urllib.parse import urlparse

    host = urlparse(url).netloc.replace("www.", "")
    return host.split(".")[0].title() if host else "Unknown"
