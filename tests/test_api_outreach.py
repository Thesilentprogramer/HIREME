from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.domain import Lead
from backend.main import app
from backend.profile.models import UserProfile
from backend.profile.store import ProfileStore
from tests.fakes import FakeAgentReachClient

SCHEMA = Path(__file__).resolve().parents[1] / "backend" / "db" / "schema.sql"
FAT = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


class OutreachLlm:
    async def complete_json(self, system: str, user: str) -> dict:
        _ = system, user
        return {
            "linkedin_dm": "Hi — interested in Backend at TestCo. Chat?",
            "cold_email": {"subject": "Backend at TestCo", "body": "Interested in the role."},
            "recruiter_note": "Strong fit for Backend at TestCo.",
        }


@pytest.mark.asyncio
async def test_outreach_draft_api_flow(tmp_path, monkeypatch):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="wellfound",
        summariser_enabled=False,
        summariser_provider="noop",
        llm_provider="noop",
        data_dir=tmp_path,
    )
    lead = Lead(
        company="TestCo",
        role="Backend Engineer",
        source_platform="wellfound",
        source_url="https://example.com/testco-outreach",
        jd_raw=FAT,
        jd_summary="Backend role",
    )
    await store.insert(lead)

    profile = UserProfile(name="Sam", skills=["Python"], summary="Engineer", parsed_at="2026-01-01")
    ProfileStore(settings.data_dir).save(profile)

    app.state.store = store
    app.state.settings = settings
    app.state.agent_reach = FakeAgentReachClient()
    app.state.llm = OutreachLlm()
    app.state.summariser = __import__(
        "backend.adapters.summariser_local", fromlist=["NoopSummariser"]
    ).NoopSummariser()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        draft = await client.post("/api/agents/draft", json={"lead_id": lead.id})
        assert draft.status_code == 200
        body = draft.json()
        assert body["ok"] is True
        assert len(body["drafts"]) == 3
        draft_id = body["drafts"][0]["id"]

        listed = await client.get(f"/api/leads/{lead.id}/outreach-drafts")
        assert listed.status_code == 200
        assert len(listed.json()["drafts"]) == 3

        pending = await client.get("/api/outreach/pending")
        assert pending.status_code == 200
        assert len(pending.json()["drafts"]) == 3

        patched = await client.patch(
            f"/api/leads/{lead.id}/outreach-drafts/{draft_id}",
            json={"content": "Edited DM content"},
        )
        assert patched.status_code == 200
        assert patched.json()["draft"]["content"] == "Edited DM content"

        sent = await client.post(f"/api/leads/{lead.id}/outreach-drafts/{draft_id}/mark-sent")
        assert sent.status_code == 200
        assert sent.json()["draft"]["sent"] in (1, True)

        boot = await client.get("/api/bootstrap")
        assert boot.json()["metrics"]["outreach_sent"] >= 1

        pending2 = await client.get("/api/outreach/pending")
        assert all(d["id"] != draft_id for d in pending2.json()["drafts"])

    await store.close()
