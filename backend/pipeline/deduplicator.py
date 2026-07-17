from __future__ import annotations

from backend.db.ports import LeadStore
from backend.domain import NormalizedLead


async def is_duplicate(lead: NormalizedLead, store: LeadStore) -> bool:
    if not lead.source_url:
        return False
    return await store.exists_by_url(lead.source_url)
