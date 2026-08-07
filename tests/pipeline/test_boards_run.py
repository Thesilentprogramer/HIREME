from __future__ import annotations

from pathlib import Path

import pytest

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.pipeline.boards_run import boards_run
from backend.profile.models import UserProfile

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"


@pytest.mark.asyncio
async def test_boards_run_intake(tmp_path, monkeypatch):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path)
    settings.app_settings_path.write_text(
        '{"careers_boards": [{"vendor": "greenhouse", "token": "acme", "label": "Acme"}]}',
        encoding="utf-8",
    )

    async def fake_fetch(token, *, label=None):
        return [
            {
                "company": label or "Acme",
                "role": "Backend Engineer",
                "source_platform": "greenhouse",
                "source_url": "https://boards.greenhouse.io/acme/jobs/1",
                "apply_url": "https://boards.greenhouse.io/acme/jobs/1",
                "jd_raw": "We need Python Kafka distributed systems engineers for our platform. " * 5,
                "location": "Remote",
                "remote": True,
            }
        ]

    monkeypatch.setattr("backend.pipeline.boards_run.fetch_board_jobs", fake_fetch)
    profile = UserProfile(roles=["Backend"], keywords=["Python"])
    result = await boards_run(store=store, settings=settings, profile=profile)
    assert result["accepted"] == 1
    assert result["boards_polled"] == 1

    # Dedup on second run
    result2 = await boards_run(store=store, settings=settings, profile=profile)
    assert result2["duplicates"] == 1
    assert result2["accepted"] == 0

    await store.close()
