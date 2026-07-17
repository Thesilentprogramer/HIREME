from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from backend.domain import NormalizedLead


def normalise(raw: dict[str, Any], *, default_platform: str = "unknown") -> NormalizedLead:
    """Convert platform raw dict to NormalizedLead. Missing fields become None."""
    posted = raw.get("posted_date")
    posted_date: date | None = None
    if isinstance(posted, date) and not isinstance(posted, datetime):
        posted_date = posted
    elif isinstance(posted, datetime):
        posted_date = posted.date()
    elif isinstance(posted, str) and posted:
        posted_date = date.fromisoformat(posted[:10])

    scraped = raw.get("scraped_at")
    if isinstance(scraped, datetime):
        scraped_at = scraped
    elif isinstance(scraped, str) and scraped:
        scraped_at = datetime.fromisoformat(scraped)
    else:
        scraped_at = datetime.now(timezone.utc)

    company = (raw.get("company") or "").strip()
    role = (raw.get("role") or raw.get("title") or "").strip()
    source_url = (raw.get("source_url") or raw.get("url") or "").strip()
    jd_raw = raw.get("jd_raw") or raw.get("description") or ""
    apply_url = raw.get("apply_url") or source_url or None

    return NormalizedLead(
        company=company,
        role=role,
        source_platform=raw.get("source_platform") or default_platform,
        source_url=source_url,
        jd_raw=jd_raw,
        posted_date=posted_date,
        location=raw.get("location"),
        remote=bool(raw.get("remote", False)),
        salary_raw=raw.get("salary_raw") or raw.get("salary"),
        apply_url=apply_url,
        scraped_at=scraped_at,
        years_required=raw.get("years_required"),
    )
