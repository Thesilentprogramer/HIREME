from __future__ import annotations

from typing import Any, Protocol


class LlmPort(Protocol):
    async def complete_json(self, system: str, user: str) -> dict[str, Any]: ...
