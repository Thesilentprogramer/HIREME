from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.main import app
from backend.settings.store import SchedulerSettings, SchedulerSettingsStore

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"


@pytest.mark.asyncio
async def test_scheduler_settings_defaults(tmp_path):
    store = SchedulerSettingsStore(tmp_path / "scheduler.json")
    state = store.load()
    assert state.match_enabled is True
    assert state.match_interval_hours == 12


@pytest.mark.asyncio
async def test_patch_scheduler_validates_interval(tmp_path):
    from backend.db.sqlite import create_memory_store

    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        bad = await client.patch(
            "/api/settings/scheduler", json={"match_interval_hours": 3}
        )
        assert bad.status_code == 400

        ok = await client.patch(
            "/api/settings/scheduler",
            json={"match_enabled": False, "match_interval_hours": 6},
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["match_enabled"] is False
        assert body["match_interval_hours"] == 6

    await store.close()


@pytest.mark.asyncio
async def test_scheduled_match_skips_when_disabled(tmp_path):
    sched = SchedulerSettingsStore(tmp_path / "scheduler.json")
    sched.save(SchedulerSettings(match_enabled=False))

    from backend.db.sqlite import create_memory_store

    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    app.state.store = store
    app.state.settings = settings
    app.state.agent_reach = AsyncMock()

    from backend.scheduler.match_job import run_scheduled_match

    with patch("backend.scheduler.match_job.match_run", new_callable=AsyncMock) as mock_match:
        await run_scheduled_match(app)
        mock_match.assert_not_called()

    await store.close()
