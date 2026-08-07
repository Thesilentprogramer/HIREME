from __future__ import annotations

from pathlib import Path

import pytest

from backend.db.sqlite import create_memory_store
from backend.domain import Lead, Stage
from backend.pipeline.context_budget import budget_text, prefer_jd_blurb
from backend.pipeline.enrichment import enrich_lead
from backend.pipeline.summarise import summarise_lead
from tests.fakes import FakeAgentReachClient, FakeLlm
from backend.adapters.summariser_local import NoopSummariser

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"
FAT = ("Python Kafka systems role with ownership and impact. " * 20).strip()


def test_context_budget_truncates():
    chunks = ["A" * 2000, "B" * 2000, "C" * 2000]
    out = budget_text(chunks, max_chars=3500)
    assert len(out) <= 3600
    assert "A" in out


def test_prefer_jd_blurb():
    assert prefer_jd_blurb("short", "LONG" * 100) == "short"
    assert prefer_jd_blurb(None, "x" * 1000).endswith("…")


@pytest.mark.asyncio
async def test_enrich_company_cached_across_leads():
    store = await create_memory_store(SCHEMA)
    a = Lead(
        company="Zepto",
        role="SDE-2",
        source_platform="wellfound",
        source_url="https://example.com/zepto-a",
        jd_raw=FAT,
        jd_summary="Backend Kafka role",
        stage=Stage.SAVED,
    )
    b = Lead(
        company="Zepto",
        role="SDE-1",
        source_platform="indeed",
        source_url="https://example.com/zepto-b",
        jd_raw=FAT,
        jd_summary="Junior backend",
        stage=Stage.SAVED,
    )
    await store.insert(a)
    await store.insert(b)

    client = FakeAgentReachClient()
    llm = FakeLlm()

    first = await enrich_lead(a.id, store=store, client=client, llm=llm)
    assert first["ok"] and first["company_cached"] is False

    second = await enrich_lead(b.id, store=store, client=client, llm=llm)
    assert second["company_cached"] is True

    await store.close()


@pytest.mark.asyncio
async def test_lazy_summarise():
    store = await create_memory_store(SCHEMA)
    lead = Lead(
        company="Acme",
        role="Eng",
        source_platform="web",
        source_url="https://example.com/acme",
        jd_raw=FAT,
    )
    await store.insert(lead)

    class TinySum:
        async def summarise(self, jd_raw: str):
            from backend.domain import JDSummary

            return JDSummary(text="Tiny summary of the role.")

    first = await summarise_lead(lead.id, store=store, summariser=TinySum())
    assert first["cached"] is False
    assert first["lead"]["jd_summary"] == "Tiny summary of the role."

    second = await summarise_lead(lead.id, store=store, summariser=NoopSummariser())
    assert second["cached"] is True

    await store.close()
