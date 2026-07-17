from __future__ import annotations

from typing import Protocol

from backend.domain import JDSummary


class SummariserPort(Protocol):
    async def summarise(self, jd_raw: str) -> JDSummary: ...
