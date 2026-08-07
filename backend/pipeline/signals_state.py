from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class SignalsState:
    role_index: int = 0
    last_role: str | None = None
    paused_until: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_index": self.role_index,
            "last_role": self.last_role,
            "paused_until": dict(self.paused_until),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SignalsState:
        paused = data.get("paused_until") or {}
        if not isinstance(paused, dict):
            paused = {}
        return cls(
            role_index=int(data.get("role_index") or 0),
            last_role=data.get("last_role"),
            paused_until={str(k): str(v) for k, v in paused.items() if v},
        )

    def is_paused(self, platform: str, *, now: datetime | None = None) -> bool:
        until = self.paused_until.get(platform)
        if not until:
            return False
        now = now or datetime.now(timezone.utc)
        try:
            dt = datetime.fromisoformat(until.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return False
        return dt > now

    def pause_until(self, platform: str, until: datetime) -> None:
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        self.paused_until[platform] = until.isoformat()

    def active_pauses(self, *, now: datetime | None = None) -> list[dict[str, str]]:
        now = now or datetime.now(timezone.utc)
        out: list[dict[str, str]] = []
        for platform, until in list(self.paused_until.items()):
            if self.is_paused(platform, now=now):
                out.append({"platform": platform, "until": until})
            else:
                self.paused_until.pop(platform, None)
        return out


class SignalsStateStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> SignalsState:
        if not self.path.exists():
            return SignalsState()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return SignalsState.from_dict(data)
        except (OSError, json.JSONDecodeError):
            pass
        return SignalsState()

    def save(self, state: SignalsState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(state.to_dict(), indent=2),
            encoding="utf-8",
        )
