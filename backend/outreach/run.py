from __future__ import annotations

import uuid
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.db.ports import LeadStore
from backend.outreach.drafter import OUTREACH_DRAFT_TYPES, draft_outreach_triple, word_count
from backend.profile.models import UserProfile


async def generate_outreach_drafts(
    *,
    lead_id: str,
    store: LeadStore,
    profile: UserProfile,
    llm: LlmPort,
    draft_types: list[str] | None = None,
) -> dict[str, Any]:
    lead = await store.get(lead_id)
    if lead is None:
        return {"ok": False, "error": "lead not found"}

    company = await store.get_company_by_name(lead.company)
    hm = None
    if lead.hiring_manager_id:
        hm = await store.get_hiring_manager(lead.hiring_manager_id)

    triple = await draft_outreach_triple(
        lead=lead,
        profile=profile,
        llm=llm,
        company=company,
        hm=hm,
    )

    requested = draft_types or list(OUTREACH_DRAFT_TYPES)
    saved: list[dict[str, Any]] = []
    for draft_type in requested:
        if draft_type not in OUTREACH_DRAFT_TYPES:
            continue
        content = triple[draft_type]
        draft_id = str(uuid.uuid4())
        await store.upsert_outreach_draft(
            draft_id=draft_id,
            lead_id=lead_id,
            draft_type=draft_type,
            content=content,
        )
        item: dict[str, Any] = {
            "id": draft_id,
            "draft_type": draft_type,
            "content": content,
            "sent": False,
        }
        if draft_type == "linkedin_dm":
            item["char_count"] = len(content)
        else:
            body = content.split("\n\n", 1)[-1] if draft_type == "cold_email" else content
            item["word_count"] = word_count(body)
        saved.append(item)

    return {"ok": True, "lead_id": lead_id, "drafts": saved}
