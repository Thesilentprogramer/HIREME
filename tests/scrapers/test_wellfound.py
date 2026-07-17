from __future__ import annotations

from datetime import datetime

import httpx
import pytest

from backend.scrapers.wellfound import WellfoundScraper


SAMPLE_PAGE = """
Senior Backend Engineer at Zepto
Bangalore, India
Remote friendly

We need engineers who love Kafka Python and distributed systems.
""" + (" More details about the role and team culture." * 40)


@pytest.mark.asyncio
async def test_wellfound_parse_and_search_with_mock():
    """Use a custom transport to mock Exa + Jina without network."""

    async def handler(request: httpx.Request) -> httpx.Response:
        if "exa.ai" in str(request.url):
            return httpx.Response(
                200,
                json={"results": [{"url": "https://wellfound.com/jobs/zepto-backend"}]},
            )
        if "r.jina.ai" in str(request.url):
            return httpx.Response(200, text=SAMPLE_PAGE)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        scraper = WellfoundScraper(exa_api_key="test-key", client=client)
        results = await scraper.search(["backend engineer"], "Bangalore")

    assert len(results) == 1
    item = results[0]
    assert item["source_platform"] == "wellfound"
    assert item["source_url"] == "https://wellfound.com/jobs/zepto-backend"
    assert "Zepto" in item["company"] or "Backend" in item["role"]
    assert item["jd_raw"]
    assert "scraped_at" in item


@pytest.mark.asyncio
async def test_wellfound_no_key_returns_empty():
    scraper = WellfoundScraper(exa_api_key="")
    results = await scraper.search(["backend"], "Bangalore")
    assert results == []


def test_parse_listing_extracts_fields():
    scraper = WellfoundScraper()
    parsed = scraper._parse_listing(
        "https://wellfound.com/jobs/1",
        "Platform Engineer at Cred\nRemote India\n" + ("word " * 50),
    )
    assert parsed["company"] == "Cred"
    assert parsed["remote"] is True
    assert parsed["source_platform"] == "wellfound"
    assert isinstance(datetime.fromisoformat(parsed["scraped_at"]), datetime)
