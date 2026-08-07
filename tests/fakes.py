from __future__ import annotations

from typing import Any

from backend.pipeline.signals_freshness import SignalsRateLimitError
from backend.scrapers.ports import DoctorChannelStatus, DoctorStatus


class FakeAgentReachClient:
    def __init__(
        self,
        *,
        search_results: dict[str, list[dict[str, Any]]] | None = None,
        read_text: str = "Company page with Glassdoor 4.2 and 500 employees.",
        doctor: DoctorStatus | None = None,
        rate_limit_fail_counts: dict[str, int] | None = None,
        twitter_handle: str | None = "testuser",
        linkedin_handle: str | None = "test-linkedin",
        timeline_results: list[dict[str, Any]] | None = None,
        linkedin_timeline_results: list[dict[str, Any]] | None = None,
        whoami_fails: bool = False,
        linkedin_whoami_fails: bool = False,
    ) -> None:
        self.search_results = search_results or {}
        self.read_text = read_text
        self._doctor = doctor or DoctorStatus(
            installed=True,
            channels=[
                DoctorChannelStatus("web", True),
                DoctorChannelStatus("linkedin", True),
                DoctorChannelStatus("twitter", True),
                DoctorChannelStatus("reddit", True),
            ],
        )
        self.searches: list[tuple] = []
        self.rate_limit_fail_counts = dict(rate_limit_fail_counts or {})
        self.twitter_handle = twitter_handle
        self.linkedin_handle = linkedin_handle
        self.timeline_results = timeline_results
        self.linkedin_timeline_results = linkedin_timeline_results
        self.whoami_fails = whoami_fails
        self.linkedin_whoami_fails = linkedin_whoami_fails
        self.timeline_calls = 0
        self.linkedin_timeline_calls = 0
        self.whoami_calls = 0

    async def doctor(self) -> DoctorStatus:
        return self._doctor

    async def install(self) -> dict[str, Any]:
        return {"ok": True, "message": "fake install"}

    async def twitter_whoami(self) -> str | None:
        self.whoami_calls += 1
        if self.whoami_fails:
            return None
        return self.twitter_handle

    async def twitter_timeline(
        self,
        *,
        limit: int = 50,
        feed_type: str = "following",
    ) -> list[dict[str, Any]]:
        _ = feed_type
        self.timeline_calls += 1
        remaining = self.rate_limit_fail_counts.get("twitter_timeline", 0)
        if remaining > 0:
            self.rate_limit_fail_counts["twitter_timeline"] = remaining - 1
            raise SignalsRateLimitError("twitter", "429 too many requests")
        rows = self.timeline_results
        if rows is None:
            return []
        return rows[:limit]

    async def linkedin_whoami(self) -> str | None:
        if self.linkedin_whoami_fails:
            return None
        return self.linkedin_handle

    async def linkedin_timeline(self, *, limit: int = 50) -> list[dict[str, Any]]:
        self.linkedin_timeline_calls += 1
        remaining = self.rate_limit_fail_counts.get("linkedin_timeline", 0)
        if remaining > 0:
            self.rate_limit_fail_counts["linkedin_timeline"] = remaining - 1
            raise SignalsRateLimitError("linkedin", "429 too many requests")
        rows = self.linkedin_timeline_results
        if rows is None:
            return []
        return rows[:limit]

    async def search(
        self,
        platform: str,
        keywords: list[str],
        location: str,
        *,
        include_domains: list[str] | None = None,
        query_template: str | None = None,
    ) -> list[dict[str, Any]]:
        self.searches.append((platform, keywords, location, include_domains, query_template))
        remaining = self.rate_limit_fail_counts.get(platform, 0)
        if remaining > 0:
            self.rate_limit_fail_counts[platform] = remaining - 1
            raise SignalsRateLimitError(platform, "429 too many requests")
        if platform in self.search_results:
            return self.search_results[platform]
        # default listing
        return [
            {
                "company": "Zepto",
                "role": "Backend Engineer",
                "source_platform": platform,
                "source_url": f"https://example.com/{platform}/zepto",
                "url": f"https://example.com/{platform}/zepto",
                "jd_raw": (
                    "We need Python Kafka distributed systems engineers for our platform team. "
                    * 20
                ),
                "location": location or "Bangalore",
                "remote": False,
                "apply_url": f"https://example.com/{platform}/zepto",
            }
        ]

    async def read(self, url: str) -> str:
        return self.read_text + f"\nurl={url}"


class FakeLlm:
    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        _ = system, user
        return {
            "company": {
                "funding_stage": "Series D",
                "tech_stack": ["Python", "Kafka"],
                "team_size": "500+",
                "glassdoor_score": 4.2,
                "red_flags": [],
                "recent_news": [],
            },
            "hiring_manager": {
                "name": "Alex Manager",
                "title": "Engineering Manager",
                "linkedin_url": "https://linkedin.com/in/alex",
                "twitter_url": None,
                "last_active": "2026-07",
            },
        }
