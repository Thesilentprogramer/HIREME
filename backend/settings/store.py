from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_INTERVALS = {6, 12, 24}
ALLOWED_EMAIL_INTERVALS = {5, 15, 30, 60}


@dataclass
class SchedulerSettings:
    match_enabled: bool = True
    match_interval_hours: int = 12
    last_match_run_at: str | None = None
    last_match_result: dict[str, Any] = field(default_factory=dict)
    email_poll_enabled: bool = False
    email_poll_interval_minutes: int = 15
    last_email_poll_at: str | None = None
    last_email_poll_result: dict[str, Any] = field(default_factory=dict)
    boards_enabled: bool = False
    boards_interval_hours: int = 12
    last_boards_run_at: str | None = None
    last_boards_result: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "match_enabled": self.match_enabled,
            "match_interval_hours": self.match_interval_hours,
            "last_match_run_at": self.last_match_run_at,
            "last_match_result": self.last_match_result,
            "email_poll_enabled": self.email_poll_enabled,
            "email_poll_interval_minutes": self.email_poll_interval_minutes,
            "last_email_poll_at": self.last_email_poll_at,
            "last_email_poll_result": self.last_email_poll_result,
            "boards_enabled": self.boards_enabled,
            "boards_interval_hours": self.boards_interval_hours,
            "last_boards_run_at": self.last_boards_run_at,
            "last_boards_result": self.last_boards_result,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SchedulerSettings:
        hours = int(data.get("match_interval_hours") or 12)
        if hours not in ALLOWED_INTERVALS:
            hours = 12
        email_mins = int(data.get("email_poll_interval_minutes") or 15)
        if email_mins not in ALLOWED_EMAIL_INTERVALS:
            email_mins = 15
        boards_hours = int(data.get("boards_interval_hours") or 12)
        if boards_hours not in ALLOWED_INTERVALS:
            boards_hours = 12
        return cls(
            match_enabled=bool(data.get("match_enabled", True)),
            match_interval_hours=hours,
            last_match_run_at=data.get("last_match_run_at"),
            last_match_result=dict(data.get("last_match_result") or {}),
            email_poll_enabled=bool(data.get("email_poll_enabled", False)),
            email_poll_interval_minutes=email_mins,
            last_email_poll_at=data.get("last_email_poll_at"),
            last_email_poll_result=dict(data.get("last_email_poll_result") or {}),
            boards_enabled=bool(data.get("boards_enabled", False)),
            boards_interval_hours=boards_hours,
            last_boards_run_at=data.get("last_boards_run_at"),
            last_boards_result=dict(data.get("last_boards_result") or {}),
        )


class SchedulerSettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> SchedulerSettings:
        if not self.path.exists():
            return SchedulerSettings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return SchedulerSettings.from_dict(data if isinstance(data, dict) else {})
        except (json.JSONDecodeError, OSError):
            return SchedulerSettings()

    def save(self, state: SchedulerSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
