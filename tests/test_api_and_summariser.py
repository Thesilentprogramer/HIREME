from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from backend.adapters.summariser_local import LocalSummariser, NoopSummariser, build_summariser
from backend.main import app
from backend.db.sqlite import create_memory_store
from backend.config import Settings


SCHEMA = Path(__file__).resolve().parents[1] / "backend" / "db" / "schema.sql"

FAT_JD = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


@pytest.mark.asyncio
async def test_local_summariser_fallback():
    s = LocalSummariser(model_name="does-not-exist-model")
    # Force fallback path without loading a real model
    s._load_attempted = True
    s._pipeline = None
    summary = await s.summarise(FAT_JD)
    assert summary.text
    assert isinstance(summary.must_haves, list)


@pytest.mark.asyncio
async def test_noop_summariser():
    s = NoopSummariser()
    summary = await s.summarise(FAT_JD)
    assert summary.text == ""


def test_build_summariser_providers():
    assert isinstance(build_summariser("noop", "x", True), NoopSummariser)
    assert isinstance(build_summariser("local", "x", False), NoopSummariser)
    assert isinstance(build_summariser("local", "x", True), LocalSummariser)


@pytest.mark.asyncio
async def test_api_bootstrap_and_scrape(monkeypatch, tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="wellfound",
        summariser_enabled=True,
        summariser_provider="noop",
        data_dir=tmp_path,
    )

    class FakeRouter:
        def __init__(self, *_a, **_k):
            pass

        @classmethod
        def from_settings(cls, _settings):
            return cls()

        async def search_all(self, keywords, location, platforms=None):
            return [
                {
                    "company": "Groww",
                    "role": "ML Engineer",
                    "source_platform": "wellfound",
                    "source_url": "https://wellfound.com/jobs/groww-1",
                    "jd_raw": FAT_JD,
                    "location": location,
                    "remote": True,
                    "apply_url": "https://wellfound.com/jobs/groww-1",
                }
            ]

    monkeypatch.setattr("backend.api.routes.SourceRouter", FakeRouter)

    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        boot = await client.get("/api/bootstrap")
        assert boot.status_code == 200
        assert boot.json()["leads"] == []

        scrape = await client.post("/api/agents/scrape", json={})
        assert scrape.status_code == 200
        body = scrape.json()
        assert body["accepted"] == 1

        leads = await client.get("/api/leads")
        assert len(leads.json()["leads"]) == 1

    await store.close()
