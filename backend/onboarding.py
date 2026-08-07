from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class OnboardingState:
    completed: bool = False
    skipped_auth: list[str] = field(default_factory=list)
    platforms_ready: list[str] = field(default_factory=list)
    last_doctor: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "completed": self.completed,
            "skipped_auth": self.skipped_auth,
            "platforms_ready": self.platforms_ready,
            "last_doctor": self.last_doctor,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OnboardingState:
        return cls(
            completed=bool(data.get("completed", False)),
            skipped_auth=list(data.get("skipped_auth") or []),
            platforms_ready=list(data.get("platforms_ready") or []),
            last_doctor=dict(data.get("last_doctor") or {}),
        )


class OnboardingStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> OnboardingState:
        if not self.path.exists():
            return OnboardingState()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return OnboardingState.from_dict(data if isinstance(data, dict) else {})
        except (json.JSONDecodeError, OSError):
            return OnboardingState()

    def save(self, state: OnboardingState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(state.to_dict(), indent=2),
            encoding="utf-8",
        )
