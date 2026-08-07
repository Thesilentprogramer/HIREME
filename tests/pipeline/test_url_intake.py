from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.domain import Lead, Stage
from backend.main import app
from backend.pipeline.url_intake import build_raw_from_url, intake_from_url, intake_manual

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"
FAT = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


def test_build_raw_from_url_infers_fields():
    raw = build_raw_from_url(
        "https://stripe.com/jobs/listing/backend-engineer",
        "Stripe is hiring a Backend Engineer.\n" + FAT,
    )
    assert raw["source_platform"] == "url_paste"
    assert raw["apply_url"] == "https://stripe.com/jobs/listing/backend-engineer"
    assert len(raw["jd_raw"]) > 80


@pytest.mark.asyncio
async def test_intake_from_url_success(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    mock_read = AsyncMock(return_value="Backend Engineer at Acme\n" + FAT)

    with patch("backend.pipeline.url_intake.FetchClient") as MockFetch:
        MockFetch.return_value.read = mock_read
        result = await intake_from_url(
            "https://example.com/jobs/1",
            store=store,
            settings=settings,
        )

    assert result["ok"] is True
    assert result["duplicate"] is False
    assert result["lead"]["stage"] == "saved"
    await store.close()


@pytest.mark.asyncio
async def test_intake_manual_success(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    result = await intake_manual(
        company="Acme",
        role="Engineer",
        jd_raw=FAT,
        store=store,
        settings=settings,
        apply_url="https://example.com/apply",
    )
    assert result["ok"] is True
    assert result["lead"]["company"] == "Acme"
    await store.close()


@pytest.mark.asyncio
async def test_apply_endpoint_requires_confirmation(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        data_dir=tmp_path,
        summariser_provider="noop",
        llm_provider="noop",
    )
    lead = Lead(
        company="A",
        role="B",
        source_platform="manual",
        source_url="https://example.com/a",
        jd_raw=FAT,
        tailored_resume_pdf="/tmp/resume.pdf",
    )
    await store.insert(lead)

    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        blocked = await client.patch(
            f"/api/leads/{lead.id}/stage", json={"stage": "applied"}
        )
        assert blocked.status_code == 400

        no_confirm = await client.post(
            f"/api/leads/{lead.id}/apply", json={"confirmed": False}
        )
        assert no_confirm.status_code == 400

        applied = await client.post(
            f"/api/leads/{lead.id}/apply",
            json={"confirmed": True, "user_notes": "done"},
        )
        assert applied.status_code == 200
        body = applied.json()
        assert body["lead"]["stage"] == "applied"
        assert body["lead"]["application_receipt"]["user_notes"] == "done"

    await store.close()


@pytest.mark.asyncio
async def test_from_url_api_duplicate(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    lead = Lead(
        company="A",
        role="B",
        source_platform="url_paste",
        source_url="https://example.com/jobs/1",
        jd_raw=FAT,
    )
    await store.insert(lead)
    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        with patch("backend.api.routes.intake_from_url", new_callable=AsyncMock) as mock:
            mock.return_value = {
                "ok": True,
                "duplicate": True,
                "lead": lead.to_dict(),
            }
            res = await client.post(
                "/api/leads/from-url", json={"url": "https://example.com/jobs/1"}
            )
            assert res.status_code == 200
            assert res.json()["duplicate"] is True

    await store.close()
