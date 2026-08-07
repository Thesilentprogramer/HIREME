from __future__ import annotations

import json

import pytest

from backend.scrapers.agent_reach import (
    CliAgentReachClient,
    _parse_doctor_channels,
    _parse_search_output,
)


def test_parse_search_json_list():
    raw = json.dumps(
        [{"url": "https://wellfound.com/jobs/1", "title": "SWE", "company": "Acme"}]
    )
    items = _parse_search_output(raw)
    assert len(items) == 1
    assert items[0]["company"] == "Acme"


def test_parse_search_url_fallback():
    items = _parse_search_output("see https://indeed.com/viewjob?jk=abc and more")
    assert items[0]["url"].startswith("https://indeed.com")


def test_parse_doctor_channels_dict():
    channels = _parse_doctor_channels(
        {
            "linkedin": {"status": "ok", "message": "ready", "active_backend": "mcp"},
            "twitter": {"status": "warn", "message": "login"},
            "reddit": {"status": "off", "message": "missing"},
        },
        "",
    )
    assert any(c.name == "linkedin" and c.healthy for c in channels)
    assert any(c.name == "twitter" and not c.healthy for c in channels)
    assert any(c.name == "reddit" and not c.healthy for c in channels)


@pytest.mark.asyncio
async def test_cli_doctor_not_installed(monkeypatch):
    client = CliAgentReachClient(binary="agent-reach-does-not-exist-xyz")
    monkeypatch.setattr(client, "resolve_binary", lambda: None)
    status = await client.doctor()
    assert status.installed is False


@pytest.mark.asyncio
async def test_ensure_package_already_present(monkeypatch):
    client = CliAgentReachClient()
    monkeypatch.setattr(client, "resolve_binary", lambda: "/fake/bin/agent-reach")

    async def fake_run(*args, timeout=30.0, exe=None):
        return 0, "Agent Reach v1.5.0\n", ""

    monkeypatch.setattr(client, "_run", fake_run)
    result = await client._ensure_package()
    assert result["ok"] is True
    assert result["already_present"] is True
    assert "1.5.0" in result["version"]


@pytest.mark.asyncio
async def test_cli_search_delegates_to_fetch(monkeypatch):
    from backend.scrapers.fetch_client import FetchClient

    client = CliAgentReachClient()

    async def fake_search(self, platform, keywords, location, **kwargs):
        _ = self, keywords, location, kwargs
        return [
            {
                "company": "Zepto",
                "role": "Backend",
                "source_platform": platform,
                "source_url": "https://wellfound.com/jobs/z",
                "jd_raw": "Python " * 100,
                "apply_url": "https://wellfound.com/jobs/z",
            }
        ]

    monkeypatch.setattr(FetchClient, "search", fake_search)
    client._fetch = FetchClient()
    results = await client.search("wellfound", ["backend"], "Bangalore")
    assert len(results) == 1
    assert results[0]["company"] == "Zepto"


@pytest.mark.asyncio
async def test_cli_search_native_for_linkedin(monkeypatch):
    client = CliAgentReachClient()
    sample = json.dumps([{"url": "https://linkedin.com/jobs/1", "title": "SWE", "company": "Acme"}])

    async def fake_native(platform, keywords, location, **kwargs):
        _ = keywords, location, kwargs
        assert platform == "linkedin"
        return [
            {
                "url": "https://linkedin.com/jobs/1",
                "title": "SWE",
                "company": "Acme",
                "snippet": "Python",
                "source_platform": "linkedin",
                "source_url": "https://linkedin.com/jobs/1",
                "apply_url": "https://linkedin.com/jobs/1",
                "jd_raw": "Python",
                "role": "SWE",
            }
        ]

    monkeypatch.setattr(client, "search_native", fake_native)
    results = await client.search("linkedin", ["backend"], "Remote")
    assert results[0]["company"] == "Acme"


@pytest.mark.asyncio
async def test_search_native_cli_parses_json(monkeypatch):
    client = CliAgentReachClient()
    payload = json.dumps(
        [{"url": "https://x.com/status/1", "text": "Hiring SWE", "author": "recruiter"}]
    )

    async def fake_opencli(*args, timeout=120.0):
        _ = args, timeout
        return 0, payload, ""

    monkeypatch.setattr(client, "_run_opencli", fake_opencli)
    monkeypatch.setattr(
        "backend.scrapers.agent_reach.shutil.which",
        lambda name: "/opt/homebrew/bin/opencli" if name == "opencli" else None,
    )
    results = await client.search_native("twitter", ["backend"], "Remote")
    assert results[0]["source_platform"] == "twitter"
    assert "x.com" in results[0]["url"]
    assert "Hiring" in results[0]["snippet"] or "Hiring" in results[0]["title"]
