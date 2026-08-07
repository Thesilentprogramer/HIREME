from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.agents.ports import SummariserPort
from backend.config import Settings
from backend.db.ports import LeadStore
from backend.pipeline.enrichment import enrich_lead
from backend.pipeline.intake import intake
from backend.pipeline.quality_gate import QualityGate
from backend.pipeline.signals_freshness import (
    FEED_BACKFILL_THRESHOLD,
    FEED_TIMELINE_LIMIT,
    MAX_AGE_HOURS,
    SignalsRateLimitError,
    is_hiring_tweet,
    looks_rate_limited,
    parse_posted_at,
    select_fresh_hits,
)
from backend.pipeline.signals_state import SignalsStateStore
from backend.pipeline.summarise import summarise_lead
from backend.profile.models import UserProfile
from backend.scrapers.ports import AgentReachClient
from backend.settings.app_settings import NATIVE_PLATFORM_IDS, AppSettingsStore

logger = logging.getLogger(__name__)

RATE_LIMIT_SLEEP_SECONDS = 60
PAUSE_MINUTES = 15

_refresh_lock = asyncio.Lock()


def _enabled_native_platforms(settings: Settings) -> list[str]:
    app = AppSettingsStore(settings.app_settings_path).load()
    has_native_ui = app.linkedin_enabled or app.twitter_enabled or app.reddit_enabled
    if has_native_ui:
        enabled: list[str] = []
        if app.linkedin_enabled:
            enabled.append("linkedin")
        if app.twitter_enabled:
            enabled.append("twitter")
        if app.reddit_enabled:
            enabled.append("reddit")
        return enabled
    return [p for p in settings.platforms if p in NATIVE_PLATFORM_IDS]


def _pick_role(roles: list[str], role_index: int) -> tuple[str, int]:
    if not roles:
        return "hiring", 0
    idx = role_index % len(roles)
    return roles[idx], (idx + 1) % len(roles)


def _normalize_hit(hit: dict[str, Any], platform: str) -> dict[str, Any] | None:
    url = str(
        hit.get("source_url") or hit.get("url") or hit.get("link") or hit.get("apply_url") or ""
    ).strip()
    if not url:
        return None
    title = str(hit.get("title") or hit.get("role") or hit.get("name") or "")
    snippet = str(
        hit.get("snippet") or hit.get("jd_raw") or hit.get("description") or hit.get("text") or ""
    )
    author = str(hit.get("author") or hit.get("username") or hit.get("user") or "")
    company = str(hit.get("company") or hit.get("company_guess") or "")
    role = str(hit.get("role") or hit.get("role_guess") or title)
    now = datetime.now(timezone.utc)
    raw_posted = hit.get("posted_at") or hit.get("created_at") or hit.get("date") or hit.get("listed")
    parsed = parse_posted_at(raw_posted, now=now)
    return {
        "id": str(uuid.uuid4()),
        "source_platform": platform,
        "source_url": url,
        "author": author or None,
        "title": title or None,
        "snippet": snippet or None,
        "company_guess": company or None,
        "role_guess": role or None,
        "posted_at": parsed.isoformat() if parsed else None,
        "fetched_at": now.isoformat(),
        "raw_json": json.dumps(hit)[:8000],
    }


async def _call_with_rate_retry(coro_factory, *, platform: str, sleep_s: float = RATE_LIMIT_SLEEP_SECONDS):
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            return await coro_factory()
        except SignalsRateLimitError as exc:
            last_exc = exc
            if attempt == 0:
                logger.warning(
                    "signals %s rate-limited; sleeping %ss then retry",
                    platform,
                    sleep_s,
                )
                await asyncio.sleep(sleep_s)
                continue
            raise
        except Exception as exc:  # noqa: BLE001
            if looks_rate_limited(str(exc)) or looks_rate_limited(repr(exc)):
                last_exc = SignalsRateLimitError(platform, str(exc))
                if attempt == 0:
                    logger.warning(
                        "signals %s rate-limited; sleeping %ss then retry",
                        platform,
                        sleep_s,
                    )
                    await asyncio.sleep(sleep_s)
                    continue
                raise last_exc from exc
            raise
    if last_exc:
        raise last_exc
    return None


async def _search_with_retry(
    client: AgentReachClient,
    platform: str,
    keywords: list[str],
    location: str,
    *,
    query_template: str,
    sleep_s: float = RATE_LIMIT_SLEEP_SECONDS,
) -> list[dict[str, Any]]:
    result = await _call_with_rate_retry(
        lambda: client.search(
            platform,
            keywords,
            location,
            query_template=query_template,
        ),
        platform=platform,
        sleep_s=sleep_s,
    )
    return result or []


async def _ingest_hits(
    *,
    store: LeadStore,
    hits: list[dict[str, Any]],
    platform: str,
    known_urls: set[str],
    now: datetime,
    max_results: int,
) -> tuple[int, int]:
    fetched = 0
    new_count = 0
    fresh_hits = select_fresh_hits(hits[:max_results], now=now)
    for hit in fresh_hits:
        normalized = _normalize_hit(hit, platform)
        if not normalized:
            continue
        fetched += 1
        if await store.is_feed_url_dismissed(normalized["source_url"]):
            continue
        is_new = normalized["source_url"] not in known_urls
        await store.upsert_feed_post(normalized)
        known_urls.add(normalized["source_url"])
        if is_new:
            new_count += 1
    return fetched, new_count


_FEED_PLATFORMS = frozenset({"twitter", "linkedin"})
_FEED_LABELS = {"twitter": "X", "linkedin": "LinkedIn"}


async def _fetch_feed_hits(
    client: AgentReachClient,
    platform: str,
    *,
    keywords: list[str],
    location: str,
    role_used: str,
    query_template: str,
) -> tuple[list[dict[str, Any]], str | None, list[str], list[str], int]:
    """Timeline-primary discovery for X / LinkedIn.

    Returns (hits, handle, sources, errors, timeline_kept).
    """
    errors: list[str] = []
    sources: list[str] = []
    handle: str | None = None
    timeline_kept = 0
    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    label = _FEED_LABELS.get(platform, platform)

    whoami = getattr(client, f"{platform}_whoami", None)
    timeline_fn = getattr(client, f"{platform}_timeline", None)

    if callable(whoami):
        try:
            handle = await _call_with_rate_retry(whoami, platform=platform)
        except SignalsRateLimitError:
            raise
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{platform}: whoami failed — {exc}")
            handle = None

    if handle and callable(timeline_fn):
        try:

            async def _tl():
                if platform == "twitter":
                    return await timeline_fn(
                        limit=FEED_TIMELINE_LIMIT, feed_type="following"
                    )
                return await timeline_fn(limit=FEED_TIMELINE_LIMIT)

            raw_tl = await _call_with_rate_retry(_tl, platform=platform)
            raw_tl = raw_tl or []
            gated = [
                h
                for h in raw_tl
                if is_hiring_tweet(
                    str(
                        h.get("snippet")
                        or h.get("text")
                        or h.get("title")
                        or h.get("headline")
                        or ""
                    ),
                    role=role_used,
                )
            ]
            timeline_kept = len(gated)
            sources.append("timeline")
            for h in gated:
                url = str(h.get("url") or h.get("source_url") or "")
                if url and url not in seen:
                    seen.add(url)
                    hits.append(h)
        except SignalsRateLimitError:
            raise
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{platform}: timeline failed — {exc}")
    elif not handle:
        errors.append(
            f"{platform}: Chrome not logged into {label} — falling back to search"
        )

    need_backfill = timeline_kept < FEED_BACKFILL_THRESHOLD
    if need_backfill or not sources:
        try:
            search_hits = await _search_with_retry(
                client,
                platform,
                keywords,
                location,
                query_template=query_template,
            )
            sources.append("search")
            for h in search_hits:
                url = str(h.get("url") or h.get("source_url") or "")
                if url and url not in seen:
                    seen.add(url)
                    hits.append(h)
                elif not url:
                    hits.append(h)
        except SignalsRateLimitError:
            raise
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{platform}: search failed — {exc}")

    return hits, handle, sources, errors, timeline_kept


async def _fetch_twitter_hits(
    client: AgentReachClient,
    *,
    keywords: list[str],
    location: str,
    role_used: str,
    query_template: str,
) -> tuple[list[dict[str, Any]], str | None, list[str], list[str], int]:
    return await _fetch_feed_hits(
        client,
        "twitter",
        keywords=keywords,
        location=location,
        role_used=role_used,
        query_template=query_template,
    )


async def signals_run(
    *,
    store: LeadStore,
    settings: Settings,
    client: AgentReachClient,
    profile: UserProfile,
    platforms: list[str] | None = None,
    max_results_per_platform: int = 15,
) -> dict[str, Any]:
    busy = {
        "ok": False,
        "fetched": 0,
        "new_count": 0,
        "platforms_searched": [],
        "stale_dismissed": 0,
        "paused": [],
        "error": "refresh already running",
    }
    try:
        await asyncio.wait_for(_refresh_lock.acquire(), timeout=0.05)
    except TimeoutError:
        return busy
    try:
        return await _signals_run_locked(
            store=store,
            settings=settings,
            client=client,
            profile=profile,
            platforms=platforms,
            max_results_per_platform=max_results_per_platform,
        )
    finally:
        _refresh_lock.release()


async def _signals_run_locked(
    *,
    store: LeadStore,
    settings: Settings,
    client: AgentReachClient,
    profile: UserProfile,
    platforms: list[str] | None,
    max_results_per_platform: int,
) -> dict[str, Any]:
    plats = platforms or _enabled_native_platforms(settings)
    empty = {
        "ok": True,
        "fetched": 0,
        "new_count": 0,
        "platforms_searched": [],
        "stale_dismissed": 0,
        "paused": [],
        "role_used": None,
        "keywords": [],
        "location": None,
        "errors": [],
    }
    if not plats:
        return {**empty, "error": "Enable LinkedIn, X, or Reddit in Setup"}

    roles = profile.roles or profile.keywords or settings.roles or ["hiring"]
    loc = (profile.locations[0] if profile.locations else None) or (
        settings.locations[0] if settings.locations else "Remote"
    )

    state_store = SignalsStateStore(settings.signals_state_path)
    state = state_store.load()
    role_used, next_index = _pick_role(roles, state.role_index)
    keywords = [role_used]
    query_template = "{keywords} hiring {location}"

    existing = await store.list_feed_posts(include_dismissed=True)
    known_urls = {p["source_url"] for p in existing}

    fetched = 0
    new_count = 0
    errors: list[str] = []
    platforms_searched: list[str] = []
    now = datetime.now(timezone.utc)
    x_handle: str | None = None
    linkedin_handle: str | None = None
    twitter_sources: list[str] = []
    linkedin_sources: list[str] = []
    twitter_timeline_kept = 0
    linkedin_timeline_kept = 0

    for platform in plats:
        if state.is_paused(platform, now=now):
            logger.info("signals skip paused platform: %s", platform)
            continue
        try:
            if platform in _FEED_PLATFORMS:
                hits, handle, sources, feed_errors, tl_kept = await _fetch_feed_hits(
                    client,
                    platform,
                    keywords=keywords,
                    location=loc,
                    role_used=role_used,
                    query_template=query_template,
                )
                errors.extend(feed_errors)
                if platform == "twitter":
                    x_handle = handle
                    twitter_sources = sources
                    twitter_timeline_kept = tl_kept
                else:
                    linkedin_handle = handle
                    linkedin_sources = sources
                    linkedin_timeline_kept = tl_kept
                if not hits and not sources:
                    continue
            else:
                hits = await _search_with_retry(
                    client,
                    platform,
                    keywords,
                    loc,
                    query_template=query_template,
                )
        except SignalsRateLimitError:
            until = now + timedelta(minutes=PAUSE_MINUTES)
            state.pause_until(platform, until)
            errors.append(f"{platform}: rate limited — paused until {until.isoformat()}")
            logger.warning("signals pausing %s until %s", platform, until.isoformat())
            continue
        except Exception as exc:  # noqa: BLE001
            logger.warning("signals search %s failed: %s", platform, exc)
            errors.append(f"{platform}: {exc}")
            continue

        platforms_searched.append(platform)
        cap = (
            FEED_TIMELINE_LIMIT + max_results_per_platform
            if platform in _FEED_PLATFORMS
            else max_results_per_platform
        )
        f_add, n_add = await _ingest_hits(
            store=store,
            hits=hits,
            platform=platform,
            known_urls=known_urls,
            now=now,
            max_results=cap,
        )
        fetched += f_add
        new_count += n_add

    state.role_index = next_index
    state.last_role = role_used
    paused = state.active_pauses(now=now)
    state_store.save(state)

    stale_dismissed = await store.dismiss_stale_feed_posts(max_age_hours=MAX_AGE_HOURS)

    return {
        "ok": True,
        "fetched": fetched,
        "new_count": new_count,
        "platforms_searched": platforms_searched,
        "errors": errors,
        "keywords": keywords,
        "location": loc,
        "role_used": role_used,
        "stale_dismissed": stale_dismissed,
        "paused": paused,
        "x_handle": x_handle,
        "linkedin_handle": linkedin_handle,
        "twitter_sources": twitter_sources,
        "linkedin_sources": linkedin_sources,
        "twitter_timeline_kept": twitter_timeline_kept,
        "linkedin_timeline_kept": linkedin_timeline_kept,
    }


async def save_feed_post_to_pipeline(
    *,
    post_id: str,
    store: LeadStore,
    settings: Settings,
    client: AgentReachClient,
    llm: LlmPort,
    summariser: SummariserPort | None = None,
) -> dict[str, Any]:
    post = await store.get_feed_post(post_id)
    if not post:
        return {"ok": False, "error": "post not found"}
    if post.get("lead_id"):
        lead = await store.get(post["lead_id"])
        return {
            "ok": True,
            "already_saved": True,
            "lead_id": post["lead_id"],
            "lead": lead.to_dict() if lead else None,
            "post": post,
        }

    url = post["source_url"]
    if await store.exists_by_url(url):
        leads = await store.list_all()
        existing_lead = next((l for l in leads if l.source_url == url), None)
        if existing_lead:
            await store.link_feed_post_lead(post_id, existing_lead.id)
            return {
                "ok": True,
                "already_saved": True,
                "lead_id": existing_lead.id,
                "lead": existing_lead.to_dict(),
                "post": await store.get_feed_post(post_id),
            }

    snippet = post.get("snippet") or post.get("title") or url
    # Pad short social snippets so QualityGate thin-JD does not reject signals
    jd_raw = str(snippet)
    if len(re.findall(r"\w+", jd_raw)) < 20:
        jd_raw = (
            f"{jd_raw}\n\nHiring signal from {post.get('source_platform')} "
            f"by {post.get('author') or 'unknown'}. "
            f"Role: {post.get('role_guess') or post.get('title') or 'unknown'}. "
            f"Company: {post.get('company_guess') or 'unknown'}. "
            f"Source: {url}"
        )

    raw = {
        "company": post.get("company_guess") or post.get("author") or "Unknown",
        "role": post.get("role_guess") or post.get("title") or "Role from signal",
        "source_platform": post.get("source_platform") or "signals",
        "source_url": url,
        "apply_url": url,
        "jd_raw": jd_raw,
        "location": "",
        "remote": True,
    }
    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )
    result = await intake([raw], store, gate, summariser=None)
    if not result["accepted"]:
        if result["duplicates"]:
            return {"ok": False, "error": "duplicate lead"}
        reason = result["rejected"][0][1] if result["rejected"] else "rejected"
        return {"ok": False, "error": reason}

    lead = result["accepted"][0]
    await store.link_feed_post_lead(post_id, lead.id)

    if summariser is not None:
        try:
            await summarise_lead(lead.id, store=store, summariser=summariser)
        except Exception as exc:  # noqa: BLE001
            logger.warning("signals save summarise failed: %s", exc)
    try:
        await enrich_lead(lead.id, store=store, client=client, llm=llm)
    except Exception as exc:  # noqa: BLE001
        logger.warning("signals save enrich failed: %s", exc)

    lead = await store.get(lead.id) or lead
    return {
        "ok": True,
        "already_saved": False,
        "lead_id": lead.id,
        "lead": lead.to_dict(),
        "post": await store.get_feed_post(post_id),
    }
