from __future__ import annotations

from typing import Any

from backend.config import Settings
from backend.db.ports import LeadStore
from backend.pipeline.intake import IntakeResult, intake
from backend.pipeline.quality_gate import QualityGate
from backend.scrapers.ports import AgentReachClient
from backend.scrapers.router import SourceRouter


async def scrape_run(
    *,
    store: LeadStore,
    settings: Settings,
    client: AgentReachClient,
    keywords: list[str] | None = None,
    location: str | None = None,
    platforms: list[str] | None = None,
    max_results_per_platform: int = 20,
) -> dict[str, Any]:
    """Deep ScrapeRun: doctor filter → Agent-Reach search → LeadIntake (no LLM)."""
    doctor = await client.doctor()

    kw = keywords or settings.roles
    loc = location or (settings.locations[0] if settings.locations else "Remote")
    plats = platforms or settings.platforms

    router = SourceRouter(
        client,
        plats,
        doctor=doctor if doctor.installed else None,
        allow_keychain=settings.allow_keychain_platforms,
    )
    raw = await router.search_all(kw, loc, platforms=plats)
    cap = max_results_per_platform * max(len(plats), 1)
    raw = raw[:cap]

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )

    # Zero LLM on scrape — summarise lazily on card open (ADR-0007)
    result: IntakeResult = await intake(
        raw,
        store,
        gate,
        summariser=None,
        default_platform=plats[0] if plats else "unknown",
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
        "doctor": {
            "installed": doctor.installed,
            "channels": [
                {"name": c.name, "healthy": c.healthy, "detail": c.detail}
                for c in doctor.channels
            ],
        },
    }
