from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.domain import Lead
from backend.main import app
from backend.profile.models import UserProfile
from backend.profile.store import ProfileStore
from backend.resume.tailor import run_tailor_pipeline

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"
FAT = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


class TailorLlm:
    """Returns distinct payloads for drafter, reviewer, and reviser calls."""

    def __init__(self) -> None:
        self.calls = 0

    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        _ = system
        self.calls += 1
        if "resume reviewer" in user.lower() or "Critique the draft" in user:
            return {
                "strengths": ["Strong Python"],
                "gaps": ["Missing Kafka keyword in bullets"],
                "suggestions": ["Mention Kafka in top bullet"],
            }
        if "Revise the resume draft" in user:
            return {
                "summary": "Backend engineer with Kafka",
                "skills": ["Python", "Kafka"],
                "experience": ["Built Kafka pipelines at scale"],
                "cover_note": "Excited to join.",
            }
        return {
            "summary": "Backend engineer",
            "skills": ["Python"],
            "experience": ["Built APIs"],
            "cover_note": "Interested in the role.",
        }


@pytest.mark.asyncio
async def test_run_tailor_pipeline_three_llm_passes():
    lead = Lead(
        company="Acme",
        role="Backend Engineer",
        source_platform="manual",
        source_url="https://example.com/acme",
        jd_raw=FAT,
    )
    profile = UserProfile(
        name="Test",
        email="t@example.com",
        skills=["Python"],
        roles=["Backend Engineer"],
        experience_bullets=["Built APIs"],
        resume_text="Backend engineer with Python experience. " * 20,
        parsed_at="2026-01-01T00:00:00+00:00",
    )
    llm = TailorLlm()
    draft = await run_tailor_pipeline(lead=lead, profile=profile, llm=llm)
    assert llm.calls == 3
    assert draft["summary"] == "Backend engineer with Kafka"
    assert draft["review"]["suggestions"]


@pytest.mark.asyncio
async def test_tailor_draft_saved_without_pdf(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    lead = Lead(
        company="Acme",
        role="Backend",
        source_platform="manual",
        source_url="https://example.com/1",
        jd_raw=FAT,
    )
    await store.insert(lead)

    profile = UserProfile(
        name="Test",
        email="t@example.com",
        skills=["Python"],
        roles=["Backend"],
        experience_bullets=["Built APIs"],
        resume_text="Resume text " * 30,
        parsed_at="2026-01-01T00:00:00+00:00",
    )
    ProfileStore(settings.data_dir).save(profile)

    app.state.store = store
    app.state.settings = settings
    app.state.llm = TailorLlm()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        draft_res = await client.post(f"/api/leads/{lead.id}/tailor-resume")
        assert draft_res.status_code == 200
        body = draft_res.json()
        assert body["pending"] is True
        assert body["draft"]["summary"]
        assert not body["lead"].get("tailored_resume_pdf")

        with patch("backend.resume.tailor._compile_pdf", new_callable=AsyncMock, return_value=True):
            approve = await client.post(f"/api/leads/{lead.id}/tailor-resume/approve")
        assert approve.status_code == 200
        assert approve.json()["lead"]["tailor_draft"] is None
    await store.close()


@pytest.mark.asyncio
async def test_approve_requires_pending_draft(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    lead = Lead(
        company="Acme",
        role="Backend",
        source_platform="manual",
        source_url="https://example.com/2",
        jd_raw=FAT,
    )
    await store.insert(lead)
    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(f"/api/leads/{lead.id}/tailor-resume/approve")
        assert res.status_code == 400
    await store.close()


@pytest.mark.asyncio
async def test_regenerate_passes_user_note(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    lead = Lead(
        company="Acme",
        role="Backend",
        source_platform="manual",
        source_url="https://example.com/3",
        jd_raw=FAT,
    )
    await store.insert(lead)
    profile = UserProfile(
        name="Test",
        email="t@example.com",
        skills=["Python"],
        roles=["Backend"],
        experience_bullets=["Built APIs"],
        resume_text="Resume text " * 30,
        parsed_at="2026-01-01T00:00:00+00:00",
    )
    ProfileStore(settings.data_dir).save(profile)

    app.state.llm = TailorLlm()
    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            f"/api/leads/{lead.id}/tailor-resume/regenerate",
            json={"user_note": "emphasize leadership"},
        )
        assert res.status_code == 200
        assert res.json()["draft"]["summary"]
    await store.close()
