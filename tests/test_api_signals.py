from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings
from backend.db.sqlite import create_memory_store
from backend.main import app
from tests.fakes import FakeAgentReachClient

SCHEMA = Path(__file__).resolve().parents[1] / "backend" / "db" / "schema.sql"


@pytest.mark.asyncio
async def test_api_signals_refresh_dismiss_save(tmp_path):
    store = await create_memory_store(SCHEMA)
    settings = Settings(
        source_platforms="linkedin",
        summariser_enabled=False,
        summariser_provider="noop",
        llm_provider="noop",
        data_dir=tmp_path,
        allow_keychain_platforms=True,
    )
    settings.app_settings_path.write_text(
        '{"linkedin_enabled": true}',
        encoding="utf-8",
    )

    fake = FakeAgentReachClient(
        search_results={
            "linkedin": [
                {
                    "url": "https://linkedin.com/posts/api-1",
                    "title": "Hiring",
                    "company": "Acme",
                    "snippet": "Backend engineer role with Python Kafka and AWS experience needed now.",
                    "author": "recruiter",
                }
            ]
        }
    )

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
        refresh = await client.post("/api/signals/refresh")
        assert refresh.status_code == 200
        assert refresh.json()["fetched"] >= 1

        listed = await client.get("/api/signals")
        assert listed.status_code == 200
        posts = listed.json()["posts"]
        assert len(posts) >= 1
        post_id = posts[0]["id"]

        saved = await client.post(f"/api/signals/{post_id}/save")
        assert saved.status_code == 200
        assert saved.json()["lead_id"]

        # Insert another for dismiss
        await store.upsert_feed_post(
            {
                "source_platform": "twitter",
                "source_url": "https://x.com/dismiss-me",
                "title": "Hiring",
                "snippet": "We need engineers",
            }
        )
        posts2 = (await client.get("/api/signals")).json()["posts"]
        dismiss_id = next(p["id"] for p in posts2 if p["source_url"].endswith("dismiss-me"))
        dismissed = await client.post(f"/api/signals/{dismiss_id}/dismiss")
        assert dismissed.status_code == 200
        remaining = (await client.get("/api/signals")).json()["posts"]
        assert all(p["id"] != dismiss_id for p in remaining)

    await store.close()
