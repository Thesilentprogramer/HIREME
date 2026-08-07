from __future__ import annotations

from pathlib import Path

import pytest

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.pipeline.scrape_run import scrape_run
from tests.fakes import FakeAgentReachClient

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"


@pytest.mark.asyncio
async def test_scrape_run_no_llm(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="wellfound",
        summariser_provider="noop",
        summariser_enabled=True,
        data_dir=tmp_path,
        llm_provider="noop",
    )
    client = FakeAgentReachClient()
    result = await scrape_run(
        store=store,
        settings=settings,
        platforms=["wellfound"],
        client=client,
    )
    assert result["accepted"] == 1
    leads = await store.list_all()
    assert leads[0].jd_summary is None  # lazy summarise — not on scrape
    await store.close()
