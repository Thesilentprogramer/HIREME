from __future__ import annotations

from typing import Any

from backend.agents.ports import SummariserPort
from backend.db.ports import LeadStore


async def summarise_lead(
    lead_id: str,
    *,
    store: LeadStore,
    summariser: SummariserPort,
    force: bool = False,
) -> dict[str, Any]:
    """Lazy JD summarise — skip if jd_summary already present."""
    lead = await store.get(lead_id)
    if lead is None:
        return {"ok": False, "error": "lead not found"}

    if lead.jd_summary and not force:
        return {"ok": True, "cached": True, "lead": lead.to_dict()}

    summary = await summariser.summarise(lead.jd_raw)
    updated = await store.update_jd_summary(lead_id, summary.text)
    return {
        "ok": True,
        "cached": False,
        "lead": updated.to_dict() if updated else lead.to_dict(),
        "summary": {
            "text": summary.text,
            "what_they_want": summary.what_they_want,
            "must_haves": summary.must_haves,
            "red_flags": summary.red_flags,
            "seniority": summary.seniority,
        },
    }
