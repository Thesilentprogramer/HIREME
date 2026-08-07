from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.pipeline.signals_freshness import (
    is_fresh,
    parse_posted_at,
    select_fresh_hits,
)
from backend.pipeline.signals_run import signals_run
from backend.pipeline.signals_state import SignalsState, SignalsStateStore
from backend.profile.models import UserProfile
from tests.fakes import FakeAgentReachClient, FakeLlm

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"


def _enable_native(settings: Settings) -> None:
    settings.app_settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings.app_settings_path.write_text(
        '{"linkedin_enabled": true, "twitter_enabled": true, "reddit_enabled": false}',
        encoding="utf-8",
    )


def test_parse_posted_at_relative_and_iso():
    now = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)
    assert parse_posted_at("Listed 2 hours ago", now=now) == now - timedelta(hours=2)
    assert parse_posted_at("3 days ago", now=now) == now - timedelta(days=3)
    assert parse_posted_at("1 week ago", now=now) == now - timedelta(weeks=1)
    iso = parse_posted_at("2026-08-06T10:00:00Z", now=now)
    assert iso is not None and iso.day == 6
    assert parse_posted_at(now.timestamp(), now=now) is not None
    assert parse_posted_at("not a date", now=now) is None


def test_is_hiring_tweet_keywords():
    from backend.pipeline.signals_freshness import is_hiring_tweet

    assert is_hiring_tweet("We're hiring a backend engineer in Mumbai")
    assert is_hiring_tweet("Looking for AI engineer interns")
    assert is_hiring_tweet("Summer intern openings #hiring")
    assert is_hiring_tweet("Join our team as Backend", role="Backend")
    assert not is_hiring_tweet("Just shipped a cool UI animation")


def test_is_fresh_and_select_hits():
    now = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)
    assert is_fresh((now - timedelta(hours=10)).isoformat(), None, now=now)
    assert not is_fresh((now - timedelta(hours=60)).isoformat(), None, now=now)
    assert is_fresh(None, None, now=now)  # undated = fresh for ingest

    hits = [
        {"url": "https://a/1", "posted_at": (now - timedelta(hours=5)).isoformat()},
        {"url": "https://a/old", "posted_at": (now - timedelta(days=5)).isoformat()},
        {"url": "https://a/u1"},
        {"url": "https://a/u2"},
        {"url": "https://a/u3"},
        {"url": "https://a/u4"},
        {"url": "https://a/u5"},
        {"url": "https://a/u6"},
    ]
    selected = select_fresh_hits(hits, now=now, undated_cap=5)
    urls = [h["url"] for h in selected]
    assert "https://a/1" in urls
    assert "https://a/old" not in urls
    assert sum(1 for u in urls if "/u" in u) == 5


@pytest.mark.asyncio
async def test_twitter_timeline_primary_skips_search_when_enough(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True, source_platforms="twitter")
    settings.app_settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings.app_settings_path.write_text(
        '{"twitter_enabled": true, "linkedin_enabled": false, "reddit_enabled": false}',
        encoding="utf-8",
    )
    now = datetime.now(timezone.utc).isoformat()
    timeline = [
        {
            "url": f"https://x.com/i/status/{i}",
            "text": f"We're hiring AI engineer #{i}",
            "author": f"u{i}",
            "posted_at": now,
        }
        for i in range(10)
    ]
    fake = FakeAgentReachClient(
        search_results={"twitter": [{"url": "https://x.com/search-should-not-run", "text": "hiring"}]},
        timeline_results=timeline,
        twitter_handle="shubham",
    )
    profile = UserProfile(roles=["Backend"], locations=["Mumbai"])
    result = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert result["x_handle"] == "shubham"
    assert result["twitter_sources"] == ["timeline"]
    assert result["twitter_timeline_kept"] == 10
    assert fake.searches == []  # no backfill
    assert result["fetched"] >= 8
    await store.close()


@pytest.mark.asyncio
async def test_linkedin_timeline_primary_skips_search_when_enough(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True)
    settings.app_settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings.app_settings_path.write_text(
        '{"linkedin_enabled": true, "twitter_enabled": false, "reddit_enabled": false}',
        encoding="utf-8",
    )
    now = datetime.now(timezone.utc).isoformat()
    timeline = [
        {
            "url": f"https://linkedin.com/feed/update/{i}",
            "text": f"We're hiring AI engineer #{i}",
            "author": f"Recruiter {i}",
            "posted_at": now,
        }
        for i in range(10)
    ]
    fake = FakeAgentReachClient(
        search_results={"linkedin": [{"url": "https://linkedin.com/jobs/should-not-run", "title": "SWE"}]},
        linkedin_timeline_results=timeline,
        linkedin_handle="shubham-indulkar",
    )
    profile = UserProfile(roles=["Backend"], locations=["Mumbai"])
    result = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert result["linkedin_handle"] == "shubham-indulkar"
    assert result["linkedin_sources"] == ["timeline"]
    assert result["linkedin_timeline_kept"] == 10
    assert not any(s[0] == "linkedin" for s in fake.searches)
    assert result["fetched"] >= 8
    await store.close()


@pytest.mark.asyncio
async def test_twitter_whoami_fail_falls_back_to_search(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True)
    settings.app_settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings.app_settings_path.write_text(
        '{"twitter_enabled": true, "linkedin_enabled": false, "reddit_enabled": false}',
        encoding="utf-8",
    )
    now = datetime.now(timezone.utc).isoformat()
    fake = FakeAgentReachClient(
        whoami_fails=True,
        timeline_results=[{"url": "https://x.com/tl", "text": "hiring", "posted_at": now}],
        search_results={
            "twitter": [
                {
                    "url": "https://x.com/from-search",
                    "text": "hiring Backend",
                    "posted_at": now,
                }
            ]
        },
    )
    profile = UserProfile(roles=["Backend"], locations=["Remote"])
    result = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert fake.timeline_calls == 0
    assert any(s[0] == "twitter" for s in fake.searches)
    assert "search" in result["twitter_sources"]
    assert result["fetched"] >= 1
    await store.close()


def test_parse_whoami():
    from backend.scrapers.agent_reach import _parse_whoami

    assert _parse_whoami('{"username": "alice"}') == "alice"
    assert _parse_whoami("@bob") == "bob"

    now = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)
    assert is_fresh((now - timedelta(hours=10)).isoformat(), None, now=now)
    assert not is_fresh((now - timedelta(hours=60)).isoformat(), None, now=now)
    assert is_fresh(None, None, now=now)  # undated = fresh for ingest

    hits = [
        {"url": "https://a/1", "posted_at": (now - timedelta(hours=5)).isoformat()},
        {"url": "https://a/old", "posted_at": (now - timedelta(days=5)).isoformat()},
        {"url": "https://a/u1"},
        {"url": "https://a/u2"},
        {"url": "https://a/u3"},
        {"url": "https://a/u4"},
        {"url": "https://a/u5"},
        {"url": "https://a/u6"},
    ]
    selected = select_fresh_hits(hits, now=now, undated_cap=5)
    urls = [h["url"] for h in selected]
    assert "https://a/1" in urls
    assert "https://a/old" not in urls
    assert sum(1 for u in urls if "/u" in u) == 5


@pytest.mark.asyncio
async def test_signals_run_dedup_and_dismiss(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="linkedin,twitter",
        data_dir=tmp_path,
        allow_keychain_platforms=True,
    )
    _enable_native(settings)

    now = datetime.now(timezone.utc).isoformat()
    fake = FakeAgentReachClient(
        search_results={
            "linkedin": [
                {
                    "url": "https://linkedin.com/posts/1",
                    "title": "Hiring Backend",
                    "company": "Acme",
                    "snippet": "We are hiring backend engineers for our platform team " * 3,
                    "author": "recruiter",
                    "posted_at": now,
                }
            ],
            "twitter": [
                {
                    "url": "https://x.com/posts/1",
                    "title": "We're hiring",
                    "company": "Beta",
                    "snippet": "Looking for senior engineers who know Python Kafka " * 3,
                    "posted_at": now,
                }
            ],
        }
    )
    profile = UserProfile(name="Sam", roles=["Backend"], keywords=["Python"], locations=["Remote"])

    result = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert result["ok"] is True
    assert result["fetched"] == 2
    assert result["new_count"] == 2
    assert result["role_used"] == "Backend"
    assert result["stale_dismissed"] == 0

    result2 = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert result2["new_count"] == 0

    posts = await store.list_feed_posts()
    assert len(posts) == 2
    await store.dismiss_feed_post(posts[0]["id"])
    remaining = await store.list_feed_posts()
    assert len(remaining) == 1

    await signals_run(store=store, settings=settings, client=fake, profile=profile)
    remaining2 = await store.list_feed_posts()
    assert len(remaining2) == 1
    assert remaining2[0]["id"] == remaining[0]["id"]

    await store.close()


@pytest.mark.asyncio
async def test_signals_round_robin_role(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True)
    _enable_native(settings)
    fake = FakeAgentReachClient(
        search_results={
            "linkedin": [{"url": "https://linkedin.com/r1", "title": "Job", "posted_at": datetime.now(timezone.utc).isoformat()}],
            "twitter": [],
        }
    )
    profile = UserProfile(roles=["Backend", "SDE", "AI"], locations=["Mumbai"])

    r1 = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    r2 = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert r1["role_used"] == "Backend"
    assert r2["role_used"] == "SDE"
    assert fake.searches[0][1] == ["Backend"]
    assert fake.searches[2][1] == ["SDE"]  # linkedin then twitter each run

    state = SignalsStateStore(settings.signals_state_path).load()
    assert state.role_index == 2
    assert state.last_role == "SDE"
    await store.close()


@pytest.mark.asyncio
async def test_signals_rate_limit_pause(tmp_path, monkeypatch):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True)
    _enable_native(settings)

    async def no_sleep(_):
        return None

    monkeypatch.setattr("backend.pipeline.signals_run.asyncio.sleep", no_sleep)

    now = datetime.now(timezone.utc).isoformat()
    fake = FakeAgentReachClient(
        search_results={
            "linkedin": [{"url": "https://linkedin.com/ok", "title": "Ok", "posted_at": now}],
            "twitter": [{"url": "https://x.com/ok", "title": "Ok", "posted_at": now}],
        },
        rate_limit_fail_counts={"linkedin": 2},  # fail retry too → pause
    )
    profile = UserProfile(roles=["Backend"], locations=["Remote"])
    result = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    assert any(p["platform"] == "linkedin" for p in result["paused"])
    assert "twitter" in result["platforms_searched"]
    assert "linkedin" not in result["platforms_searched"]

    # Second run should skip paused linkedin without searching it
    fake.searches.clear()
    fake.rate_limit_fail_counts.clear()
    result2 = await signals_run(store=store, settings=settings, client=fake, profile=profile)
    searched = [s[0] for s in fake.searches]
    assert "linkedin" not in searched
    assert any(p["platform"] == "linkedin" for p in result2["paused"])
    await store.close()


@pytest.mark.asyncio
async def test_signals_refresh_lock(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, allow_keychain_platforms=True)
    _enable_native(settings)

    started = asyncio.Event()
    release = asyncio.Event()

    class SlowClient(FakeAgentReachClient):
        async def search(self, platform, keywords, location, **kwargs):
            started.set()
            await release.wait()
            return await super().search(platform, keywords, location, **kwargs)

    client = SlowClient(
        search_results={
            "linkedin": [{"url": "https://linkedin.com/slow", "title": "x"}],
            "twitter": [],
        }
    )
    profile = UserProfile(roles=["Backend"], locations=["Remote"])

    task = asyncio.create_task(
        signals_run(store=store, settings=settings, client=client, profile=profile)
    )
    await started.wait()
    busy = await signals_run(store=store, settings=settings, client=client, profile=profile)
    assert busy["ok"] is False
    assert busy["error"] == "refresh already running"
    release.set()
    first = await task
    assert first["ok"] is True
    await store.close()


@pytest.mark.asyncio
async def test_dismiss_stale_feed_posts(tmp_path):
    store = await create_memory_store(SCHEMA)
    old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    fresh = datetime.now(timezone.utc).isoformat()
    await store.upsert_feed_post(
        {
            "source_platform": "twitter",
            "source_url": "https://x.com/old",
            "title": "old",
            "posted_at": old,
            "fetched_at": old,
        }
    )
    await store.upsert_feed_post(
        {
            "source_platform": "twitter",
            "source_url": "https://x.com/new",
            "title": "new",
            "posted_at": fresh,
            "fetched_at": fresh,
        }
    )
    n = await store.dismiss_stale_feed_posts(max_age_hours=48)
    assert n == 1
    posts = await store.list_feed_posts()
    assert len(posts) == 1
    assert posts[0]["source_url"] == "https://x.com/new"
    await store.close()


@pytest.mark.asyncio
async def test_save_feed_post_to_pipeline(tmp_path):
    from backend.pipeline.signals_run import save_feed_post_to_pipeline

    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, summariser_provider="noop")
    post_id = await store.upsert_feed_post(
        {
            "source_platform": "linkedin",
            "source_url": "https://linkedin.com/posts/save-me",
            "author": "hm",
            "title": "Backend Engineer",
            "snippet": "Hiring backend engineers for distributed systems Python Kafka AWS.",
            "company_guess": "Zepto",
            "role_guess": "Backend Engineer",
        }
    )
    fake = FakeAgentReachClient()
    llm = FakeLlm()
    summariser = __import__(
        "backend.adapters.summariser_local", fromlist=["NoopSummariser"]
    ).NoopSummariser()

    result = await save_feed_post_to_pipeline(
        post_id=post_id,
        store=store,
        settings=settings,
        client=fake,
        llm=llm,
        summariser=summariser,
    )
    assert result["ok"] is True
    assert result["lead_id"]
    post = await store.get_feed_post(post_id)
    assert post and post["lead_id"] == result["lead_id"]

    await store.close()


def test_signals_state_roundtrip(tmp_path):
    path = tmp_path / "signals_state.json"
    store = SignalsStateStore(path)
    state = SignalsState(role_index=1, last_role="SDE")
    state.pause_until("linkedin", datetime.now(timezone.utc) + timedelta(minutes=15))
    store.save(state)
    loaded = store.load()
    assert loaded.role_index == 1
    assert loaded.last_role == "SDE"
    assert loaded.is_paused("linkedin")
