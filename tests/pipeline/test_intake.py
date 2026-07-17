from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from backend.adapters.summariser_local import NoopSummariser
from backend.db.sqlite import create_memory_store
from backend.pipeline.intake import intake
from backend.pipeline.quality_gate import QualityGate

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"

FAT_JD = " ".join(
    [
        "We are hiring a Backend Engineer with Python, Kafka, and distributed systems experience.",
        "You will own services end to end and collaborate with product.",
    ]
    * 15
)


@pytest.fixture
async def store():
    s = await create_memory_store(SCHEMA)
    yield s
    await s.close()


@pytest.mark.asyncio
async def test_intake_accepts_and_dedups(store):
    gate = QualityGate()
    raw = [
        {
            "company": "Zepto",
            "role": "SDE-2",
            "source_platform": "wellfound",
            "source_url": "https://wellfound.com/jobs/zepto-1",
            "jd_raw": FAT_JD,
            "location": "Bangalore",
            "remote": False,
            "salary_raw": "₹30 LPA",
            "apply_url": "https://wellfound.com/jobs/zepto-1",
            "posted_date": date.today().isoformat(),
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        }
    ]

    first = await intake(raw, store, gate, summariser=NoopSummariser())
    assert len(first["accepted"]) == 1
    assert first["duplicates"] == 0

    second = await intake(raw, store, gate, summariser=NoopSummariser())
    assert len(second["accepted"]) == 0
    assert second["duplicates"] == 1

    leads = await store.list_all()
    assert len(leads) == 1
    assert leads[0].company == "Zepto"


@pytest.mark.asyncio
async def test_intake_rejects_thin_jd(store):
    gate = QualityGate()
    raw = [
        {
            "company": "Acme",
            "role": "Engineer",
            "source_url": "https://example.com/1",
            "jd_raw": "short",
            "apply_url": "https://example.com/1",
        }
    ]
    result = await intake(raw, store, gate, summariser=NoopSummariser())
    assert len(result["accepted"]) == 0
    assert len(result["rejected"]) == 1
    assert "thin JD" in result["rejected"][0][1]
