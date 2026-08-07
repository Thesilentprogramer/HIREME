from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

MAX_AGE_HOURS = 48
UNDATED_CAP_PER_PLATFORM = 5
# Shared feed discovery (X Following + LinkedIn home timeline)
FEED_TIMELINE_LIMIT = 50
FEED_BACKFILL_THRESHOLD = 8
TWITTER_TIMELINE_LIMIT = FEED_TIMELINE_LIMIT
TWITTER_BACKFILL_THRESHOLD = FEED_BACKFILL_THRESHOLD

# Timeline soft gate — case-insensitive substring match
HIRING_KEYWORDS: tuple[str, ...] = (
    "hiring",
    "we're hiring",
    "we are hiring",
    "open role",
    "open roles",
    "job",
    "jobs",
    "sde",
    "engineer",
    "apply",
    "#hiring",
    "ai engineer",
    "intern",
    "internship",
)

_RATE_LIMIT_MARKERS = (
    "rate limit",
    "rate_limit",
    "429",
    "too many requests",
    "throttl",
    "locked",
    "try again later",
    "temporarily unavailable",
)


class SignalsRateLimitError(Exception):
    def __init__(self, platform: str, detail: str = "") -> None:
        self.platform = platform
        self.detail = detail
        super().__init__(detail or f"rate limited: {platform}")


def looks_rate_limited(text: str) -> bool:
    low = (text or "").lower()
    return any(m in low for m in _RATE_LIMIT_MARKERS)


def is_hiring_tweet(text: str, *, role: str | None = None) -> bool:
    """Soft keyword gate for Following-timeline tweets."""
    blob = (text or "").lower()
    if not blob.strip():
        return False
    for kw in HIRING_KEYWORDS:
        if kw in blob:
            return True
    if role and role.strip() and role.strip().lower() in blob:
        return True
    return False


_RELATIVE_RE = re.compile(
    r"(?:listed\s+)?(\d+)\s*(second|minute|hour|day|week|month|year)s?\s*ago",
    re.IGNORECASE,
)
_JUST_NOW_RE = re.compile(r"\b(just\s+now|today|moments?\s+ago)\b", re.IGNORECASE)


def parse_posted_at(raw: Any, *, now: datetime | None = None) -> datetime | None:
    """Parse ISO, unix, or relative phrases into timezone-aware UTC datetime."""
    if raw is None or raw == "":
        return None
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    if isinstance(raw, (int, float)):
        ts = float(raw)
        if ts > 1e12:  # milliseconds
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None

    s = str(raw).strip()
    if not s:
        return None

    if _JUST_NOW_RE.search(s) and not _RELATIVE_RE.search(s):
        return now

    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    # Twitter-ish: "Mon Aug 04 12:00:00 +0000 2026"
    for fmt in (
        "%a %b %d %H:%M:%S %z %Y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue

    m = _RELATIVE_RE.search(s)
    if not m:
        return None
    amount = int(m.group(1))
    unit = m.group(2).lower()
    delta_map = {
        "second": timedelta(seconds=amount),
        "minute": timedelta(minutes=amount),
        "hour": timedelta(hours=amount),
        "day": timedelta(days=amount),
        "week": timedelta(weeks=amount),
        "month": timedelta(days=30 * amount),
        "year": timedelta(days=365 * amount),
    }
    delta = delta_map.get(unit)
    if delta is None:
        return None
    return now - delta


def age_hours(
    posted_at: str | datetime | None,
    fetched_at: str | datetime | None,
    *,
    now: datetime | None = None,
) -> float | None:
    """Hours since best available timestamp; None if neither parses."""
    now = now or datetime.now(timezone.utc)
    dt = None
    if posted_at is not None:
        dt = posted_at if isinstance(posted_at, datetime) else parse_posted_at(posted_at, now=now)
    if dt is None and fetched_at is not None:
        dt = fetched_at if isinstance(fetched_at, datetime) else parse_posted_at(fetched_at, now=now)
    if dt is None:
        return None
    return (now - dt).total_seconds() / 3600.0


def is_fresh(
    posted_at: str | datetime | None,
    fetched_at: str | datetime | None = None,
    *,
    max_age_hours: float = MAX_AGE_HOURS,
    now: datetime | None = None,
) -> bool:
    """True if age <= max_age_hours. Undated (no timestamps) treated as fresh for ingest."""
    hours = age_hours(posted_at, fetched_at, now=now)
    if hours is None:
        return True
    return hours <= max_age_hours


def select_fresh_hits(
    hits: list[dict[str, Any]],
    *,
    max_age_hours: float = MAX_AGE_HOURS,
    undated_cap: int = UNDATED_CAP_PER_PLATFORM,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Prefer dated-fresh hits; keep up to undated_cap undated; drop dated-stale."""
    now = now or datetime.now(timezone.utc)
    dated: list[dict[str, Any]] = []
    undated: list[dict[str, Any]] = []

    for hit in hits:
        posted_raw = hit.get("posted_at") or hit.get("created_at") or hit.get("date") or hit.get("listed")
        parsed = parse_posted_at(posted_raw, now=now)
        if parsed is not None:
            hit = {**hit, "posted_at": parsed.isoformat()}
            if is_fresh(parsed, None, max_age_hours=max_age_hours, now=now):
                dated.append(hit)
        else:
            # Clear unparseable posted_at so ingest treats as undated
            hit = {**hit, "posted_at": None}
            undated.append(hit)

    return dated + undated[:undated_cap]
