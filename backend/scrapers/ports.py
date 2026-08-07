from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class DoctorChannelStatus:
    name: str
    healthy: bool
    detail: str = ""


@dataclass
class DoctorStatus:
    installed: bool
    channels: list[DoctorChannelStatus] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def healthy_names(self) -> set[str]:
        return {c.name for c in self.channels if c.healthy}

    def is_channel_healthy(self, name: str) -> bool:
        for c in self.channels:
            if c.name == name or c.name == name.replace("twitter", "x"):
                return c.healthy
        # Unknown channel — allow web searches to proceed
        return name in {"web", "exa"} or not self.channels


class AgentReachClient(Protocol):
    async def doctor(self) -> DoctorStatus: ...

    async def search(
        self,
        platform: str,
        keywords: list[str],
        location: str,
        *,
        include_domains: list[str] | None = None,
        query_template: str | None = None,
    ) -> list[dict[str, Any]]: ...

    async def read(self, url: str) -> str: ...

    async def install(self) -> dict[str, Any]: ...

    async def twitter_whoami(self) -> str | None: ...

    async def twitter_timeline(
        self,
        *,
        limit: int = 50,
        feed_type: str = "following",
    ) -> list[dict[str, Any]]: ...

    async def linkedin_whoami(self) -> str | None: ...

    async def linkedin_timeline(self, *, limit: int = 50) -> list[dict[str, Any]]: ...
