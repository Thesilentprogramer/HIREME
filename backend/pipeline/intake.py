from __future__ import annotations

from typing import Any, TypedDict

from backend.agents.ports import SummariserPort
from backend.db.ports import LeadStore
from backend.domain import Lead, NormalizedLead, Stage
from backend.pipeline import deduplicator, normaliser
from backend.pipeline.quality_gate import QualityGate


class IntakeResult(TypedDict):
    accepted: list[Lead]
    rejected: list[tuple[NormalizedLead, str]]
    duplicates: int


async def intake(
    raw_leads: list[dict[str, Any]],
    store: LeadStore,
    gate: QualityGate,
    *,
    summariser: SummariserPort | None = None,
    default_platform: str = "unknown",
) -> IntakeResult:
    """Deep LeadIntake: normalise → dedup → gate → summarise → persist."""
    accepted: list[Lead] = []
    rejected: list[tuple[NormalizedLead, str]] = []
    duplicates = 0

    for raw in raw_leads:
        nl = normaliser.normalise(raw, default_platform=default_platform)

        if await deduplicator.is_duplicate(nl, store):
            duplicates += 1
            continue

        gate_result = gate.evaluate(nl)
        if not gate_result.passed:
            rejected.append((nl, gate_result.reason or "rejected"))
            continue

        jd_summary: str | None = None
        fit_score: float | None = None
        if summariser is not None:
            summary = await summariser.summarise(nl.jd_raw)
            jd_summary = summary.text
            fit_score = summary.fit_score

        lead = Lead(
            company=nl.company,
            role=nl.role,
            source_platform=nl.source_platform,
            source_url=nl.source_url,
            apply_url=nl.apply_url,
            jd_raw=nl.jd_raw,
            jd_summary=jd_summary,
            salary_range=nl.salary_raw,
            location=nl.location,
            remote=nl.remote,
            stage=Stage.SAVED,
            fit_score=fit_score,
            match_score=raw.get("match_score"),
        )
        await store.insert(lead)
        accepted.append(lead)

    return IntakeResult(accepted=accepted, rejected=rejected, duplicates=duplicates)
