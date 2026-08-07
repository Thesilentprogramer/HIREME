from __future__ import annotations

import pytest

from backend.scrapers.greenhouse import fetch_board_jobs


@pytest.mark.asyncio
async def test_fetch_board_jobs_normalizes(monkeypatch):
    class FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "jobs": [
                    {
                        "id": 99,
                        "title": "Backend Engineer",
                        "absolute_url": "https://boards.greenhouse.io/acme/jobs/99",
                        "content": "Build APIs with Python and Kafka for our platform team.",
                        "location": {"name": "Remote"},
                        "departments": [{"name": "Engineering"}],
                    }
                ]
            }

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params=None):
            assert "acme" in url
            return FakeResp()

    monkeypatch.setattr("backend.scrapers.greenhouse.httpx.AsyncClient", FakeClient)
    jobs = await fetch_board_jobs("acme", label="Acme")
    assert len(jobs) == 1
    assert jobs[0]["company"] == "Acme"
    assert jobs[0]["role"] == "Backend Engineer"
    assert jobs[0]["source_platform"] == "greenhouse"
    assert jobs[0]["apply_url"].endswith("/99")
