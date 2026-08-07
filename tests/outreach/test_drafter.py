from __future__ import annotations

import pytest

from backend.domain import Lead
from backend.outreach.drafter import (
    LINKEDIN_MAX_CHARS,
    draft_outreach_triple,
    validate_and_trim,
    word_count,
)
from backend.profile.models import UserProfile


class FakeOutreachLlm:
    def __init__(self, payload: dict | None = None) -> None:
        self.payload = payload or {
            "linkedin_dm": "Hi — interested in the Backend role at Acme. Open to a chat?",
            "cold_email": {
                "subject": "Backend at Acme",
                "body": "I'm interested in the Backend role at Acme. Free for 15 minutes?",
            },
            "recruiter_note": "Strong fit for Backend at Acme. Happy to share a tailored résumé.",
        }
        self.calls = 0

    async def complete_json(self, system: str, user: str) -> dict:
        self.calls += 1
        _ = system, user
        return self.payload


@pytest.mark.asyncio
async def test_draft_outreach_triple_returns_three_types():
    lead = Lead(
        company="Acme",
        role="Backend Engineer",
        source_platform="wellfound",
        source_url="https://example.com/acme",
        jd_raw="Build APIs with Python and Kafka. " * 20,
        jd_summary="Python Kafka backend role",
    )
    profile = UserProfile(name="Sam", skills=["Python", "Kafka"], summary="Backend engineer")
    llm = FakeOutreachLlm()
    drafts = await draft_outreach_triple(lead=lead, profile=profile, llm=llm)
    assert set(drafts.keys()) == {"linkedin_dm", "cold_email", "recruiter_note"}
    assert "Subject:" in drafts["cold_email"]
    assert len(drafts["linkedin_dm"]) <= LINKEDIN_MAX_CHARS
    assert word_count(drafts["recruiter_note"]) <= 100


@pytest.mark.asyncio
async def test_validate_trims_overlong_dm():
    lead = Lead(
        company="Acme",
        role="Backend",
        source_platform="x",
        source_url="https://example.com/x",
        jd_raw="x " * 50,
    )
    profile = UserProfile(name="Sam")
    long_dm = "word " * 100
    trimmed = validate_and_trim(
        {
            "linkedin_dm": long_dm,
            "cold_email": "Subject: Hi\n\nShort body here.",
            "recruiter_note": "Short note.",
        },
        lead=lead,
        profile=profile,
    )
    assert len(trimmed["linkedin_dm"]) <= LINKEDIN_MAX_CHARS


@pytest.mark.asyncio
async def test_noop_llm_falls_back():
    lead = Lead(
        company="Acme",
        role="Backend",
        source_platform="x",
        source_url="https://example.com/y",
        jd_raw="y " * 50,
    )
    profile = UserProfile(name="Sam")
    llm = FakeOutreachLlm(payload={})
    drafts = await draft_outreach_triple(lead=lead, profile=profile, llm=llm)
    assert drafts["linkedin_dm"]
    assert drafts["cold_email"]
    assert drafts["recruiter_note"]
