from __future__ import annotations

from typing import Any

from backend.config import Settings
from backend.db.ports import LeadStore
from backend.pipeline.intake import IntakeResult, intake
from backend.pipeline.quality_gate import QualityGate
from backend.profile.models import UserProfile
from backend.scrapers.ports import AgentReachClient
from backend.scrapers.router import SourceRouter
from backend.vectors.store import VectorStore


async def match_run(
    *,
    store: LeadStore,
    settings: Settings,
    client: AgentReachClient,
    profile: UserProfile,
    platforms: list[str] | None = None,
    max_results_per_platform: int = 15,
) -> dict[str, Any]:
    """Profile-driven job discovery with LanceDB-style semantic ranking."""
    if not profile.is_ready():
        return {
            "accepted": 0,
            "rejected": 0,
            "duplicates": 0,
            "leads": [],
            "error": "Upload and parse a resume first",
        }

    vectors = VectorStore(settings.data_dir)
    # NVIDIA embeddings endpoint requires an NVIDIA API key (not OpenAI).
    api_key = settings.nvidia_api_key
    await vectors.upsert_profile(profile, api_key=api_key)

    doctor = await client.doctor()
    plats = platforms or settings.platforms
    keywords = profile.roles or profile.keywords or settings.roles
    loc = (profile.locations[0] if profile.locations else None) or (
        settings.locations[0] if settings.locations else "Remote"
    )

    router = SourceRouter(
        client,
        plats,
        doctor=doctor if doctor.installed else None,
        allow_keychain=settings.allow_keychain_platforms,
    )
    raw = await router.search_all(keywords, loc, platforms=plats)

    for hit in raw:
        hit["match_score"] = await vectors.score_hit(hit, profile, api_key=api_key)

    raw.sort(key=lambda h: h.get("match_score", 0), reverse=True)
    cap = max_results_per_platform * max(len(plats), 1)
    raw = raw[:cap]

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )
    result: IntakeResult = await intake(raw, store, gate, summariser=None)

    return {
        "accepted": len(result["accepted"]),
        "rejected": len(result["rejected"]),
        "duplicates": result["duplicates"],
        "leads": [lead.to_dict() for lead in result["accepted"]],
        "rejection_reasons": [
            {"company": nl.company, "role": nl.role, "reason": reason}
            for nl, reason in result["rejected"]
        ],
        "profile_keywords": keywords,
        "location": loc,
    }
