from __future__ import annotations

from typing import Any

from backend.config import Settings
from backend.db.ports import LeadStore
from backend.pipeline.intake import IntakeResult, intake
from backend.pipeline.quality_gate import QualityGate
from backend.profile.models import UserProfile
from backend.scrapers.greenhouse import fetch_board_jobs
from backend.settings.app_settings import AppSettingsStore


def _keyword_filter(jobs: list[dict[str, Any]], profile: UserProfile | None) -> list[dict[str, Any]]:
    if not profile:
        return jobs
    terms = [t.lower() for t in (profile.roles + profile.keywords) if t]
    if not terms:
        return jobs
    filtered: list[dict[str, Any]] = []
    for job in jobs:
        hay = f"{job.get('role', '')} {job.get('jd_raw', '')} {job.get('location', '')}".lower()
        if any(t in hay for t in terms):
            filtered.append(job)
    return filtered or jobs  # if nothing matches, keep all rather than empty


async def boards_run(
    *,
    store: LeadStore,
    settings: Settings,
    profile: UserProfile | None = None,
) -> dict[str, Any]:
    app = AppSettingsStore(settings.app_settings_path).load()
    boards = list(app.careers_boards or [])
    if not boards:
        return {
            "accepted": 0,
            "rejected": 0,
            "duplicates": 0,
            "boards_polled": 0,
            "error": "Add Greenhouse boards in Setup",
            "leads": [],
        }

    all_jobs: list[dict[str, Any]] = []
    errors: list[str] = []
    for board in boards:
        if not isinstance(board, dict):
            continue
        vendor = str(board.get("vendor") or "greenhouse").lower()
        token = str(board.get("token") or "").strip()
        label = str(board.get("label") or token).strip()
        if vendor != "greenhouse" or not token:
            continue
        jobs = await fetch_board_jobs(token, label=label or None)
        if not jobs:
            errors.append(f"{token}: no jobs or fetch failed")
        all_jobs.extend(jobs)

    all_jobs = _keyword_filter(all_jobs, profile)

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
        min_jd_words=10,
    )
    result: IntakeResult = await intake(all_jobs, store, gate, summariser=None)

    return {
        "accepted": len(result["accepted"]),
        "rejected": len(result["rejected"]),
        "duplicates": result["duplicates"],
        "boards_polled": len(boards),
        "jobs_fetched": len(all_jobs),
        "errors": errors,
        "leads": [lead.to_dict() for lead in result["accepted"]],
        "rejection_reasons": [
            {"company": nl.company, "role": nl.role, "reason": reason}
            for nl, reason in result["rejected"]
        ],
    }
