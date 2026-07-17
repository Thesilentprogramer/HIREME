from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from backend.adapters.summariser_local import build_summariser
from backend.config import Settings
from backend.pipeline.intake import intake
from backend.pipeline.quality_gate import QualityGate
from backend.scrapers.router import SourceRouter

router = APIRouter()


class ScrapeRequest(BaseModel):
    platforms: list[str] | None = None
    keywords: list[str] | None = None
    location: str | None = None
    max_results_per_platform: int = Field(default=20, ge=1, le=100)


@router.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/api/bootstrap")
async def bootstrap(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    leads = await store.list_all()
    return {
        "leads": [lead.to_dict() for lead in leads],
        "reminders": [],
        "agent_statuses": {},
        "intel_feed": [],
        "metrics": {
            "applied_this_week": 0,
            "in_interview": 0,
            "awaiting_response": 0,
            "outreach_sent": 0,
            "response_rate": 0.0,
        },
    }


@router.get("/api/leads")
async def list_leads(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    leads = await store.list_all()
    return {"leads": [lead.to_dict() for lead in leads]}


@router.post("/api/agents/scrape")
async def scrape(request: Request, body: ScrapeRequest) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store

    keywords = body.keywords or settings.roles
    location = body.location or (settings.locations[0] if settings.locations else "Remote")
    platforms = body.platforms or settings.platforms

    router_scraper = SourceRouter.from_settings(settings)
    raw = await router_scraper.search_all(keywords, location, platforms=platforms)
    # Cap per request
    raw = raw[: body.max_results_per_platform * max(len(platforms), 1)]

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )
    summariser = None
    if settings.summariser_enabled:
        summariser = build_summariser(
            settings.summariser_provider,
            settings.summariser_model,
            settings.summariser_enabled,
        )

    result = await intake(
        raw,
        store,
        gate,
        summariser=summariser,
        default_platform=platforms[0] if platforms else "unknown",
    )

    return {
        "accepted": len(result["accepted"]),
        "rejected": len(result["rejected"]),
        "duplicates": result["duplicates"],
        "leads": [lead.to_dict() for lead in result["accepted"]],
        "rejection_reasons": [
            {"company": nl.company, "role": nl.role, "reason": reason}
            for nl, reason in result["rejected"]
        ],
    }
