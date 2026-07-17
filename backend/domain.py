from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


class Stage(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    CLOSED = "closed"


@dataclass
class NormalizedLead:
    """Platform-agnostic lead shape. Missing fields are None, never omitted."""

    company: str
    role: str
    source_platform: str
    source_url: str
    jd_raw: str
    posted_date: date | None
    location: str | None
    remote: bool
    salary_raw: str | None
    apply_url: str | None
    scraped_at: datetime
    years_required: int | None = None


@dataclass
class JDSummary:
    text: str
    what_they_want: list[str] = field(default_factory=list)
    must_haves: list[str] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)
    seniority: str | None = None
    fit_score: float | None = None


@dataclass
class Lead:
    company: str
    role: str
    source_platform: str
    source_url: str
    jd_raw: str
    id: str = field(default_factory=lambda: str(uuid4()))
    jd_summary: str | None = None
    deadline: date | None = None
    salary_range: str | None = None
    location: str | None = None
    remote: bool = False
    stage: Stage = Stage.SAVED
    fit_score: float | None = None
    quality_score: float | None = None
    hiring_manager_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "company": self.company,
            "role": self.role,
            "source_platform": self.source_platform,
            "source_url": self.source_url,
            "jd_raw": self.jd_raw,
            "jd_summary": self.jd_summary,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "salary_range": self.salary_range,
            "location": self.location,
            "remote": self.remote,
            "stage": self.stage.value if isinstance(self.stage, Stage) else self.stage,
            "fit_score": self.fit_score,
            "quality_score": self.quality_score,
            "hiring_manager_id": self.hiring_manager_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
        }
