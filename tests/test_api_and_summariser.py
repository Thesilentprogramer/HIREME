from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.domain import Lead, Stage
from backend.main import app
from backend.onboarding import OnboardingStore
from tests.fakes import FakeAgentReachClient

SCHEMA = Path(__file__).resolve().parents[1] / "backend" / "db" / "schema.sql"
FAT = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


@pytest.mark.asyncio
async def test_api_bootstrap_scrape_stage_onboarding(tmp_path, monkeypatch):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="wellfound",
        summariser_enabled=True,
        summariser_provider="noop",
        llm_provider="noop",
        data_dir=tmp_path,
    )
    fake = FakeAgentReachClient()

    app.state.store = store
    app.state.settings = settings
    app.state.agent_reach = fake
    app.state.llm = __import__(
        "backend.adapters.llm_openai_compatible", fromlist=["NoopLlm"]
    ).NoopLlm()
    app.state.summariser = __import__(
        "backend.adapters.summariser_local", fromlist=["NoopSummariser"]
    ).NoopSummariser()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        boot = await client.get("/api/bootstrap")
        assert boot.status_code == 200
        assert "onboarding" in boot.json()

        scrape = await client.post("/api/agents/scrape", json={"platforms": ["wellfound"]})
        assert scrape.status_code == 200
        assert scrape.json()["accepted"] == 1

        leads = await client.get("/api/leads")
        lead_id = leads.json()["leads"][0]["id"]

        patched = await client.post(
            f"/api/leads/{lead_id}/apply",
            json={"confirmed": True},
        )
        assert patched.status_code == 200
        assert patched.json()["lead"]["stage"] == "applied"

        detail = await client.get(f"/api/leads/{lead_id}")
        assert detail.status_code == 200

        doctor = await client.post("/api/onboarding/doctor")
        assert doctor.status_code == 200
        assert doctor.json()["installed"] is True

        complete = await client.post(
            "/api/onboarding/complete",
            json={"skipped_auth": ["linkedin"], "platforms_ready": ["web"]},
        )
        assert complete.json()["completed"] is True

        loaded = OnboardingStore(settings.onboarding_path).load()
        assert loaded.completed and "linkedin" in loaded.skipped_auth

    await store.close()


@pytest.mark.asyncio
async def test_stage_update_direct(tmp_path):
    store = await create_memory_store(SCHEMA)
    lead = Lead(
        company="A",
        role="B",
        source_platform="indeed",
        source_url="https://example.com/a",
        jd_raw=FAT,
    )
    await store.insert(lead)
    updated = await store.update_stage(lead.id, Stage.INTERVIEW)
    assert updated and updated.stage == Stage.INTERVIEW
    await store.close()
