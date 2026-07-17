from __future__ import annotations

from typing import Protocol

from backend.domain import Lead


class LeadStore(Protocol):
    async def exists_by_url(self, url: str) -> bool: ...

    async def insert(self, lead: Lead) -> str: ...

    async def list_all(self) -> list[Lead]: ...

    async def get(self, lead_id: str) -> Lead | None: ...
