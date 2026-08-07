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
    apply_url: str | None = None
    jd_summary: str | None = None
    deadline: date | None = None
    salary_range: str | None = None
    location: str | None = None
    remote: bool = False
    stage: Stage = Stage.SAVED
    fit_score: float | None = None
    quality_score: float | None = None
    match_score: float | None = None
    hiring_manager_id: str | None = None
    tailored_resume_tex: str | None = None
    tailored_resume_pdf: str | None = None
    cover_note: str | None = None
    applied_at: datetime | None = None
    application_receipt: dict[str, Any] | None = None
    tailor_draft: dict[str, Any] | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "company": self.company,
            "role": self.role,
            "source_platform": self.source_platform,
            "source_url": self.source_url,
            "apply_url": self.apply_url,
            "jd_raw": self.jd_raw,
            "jd_summary": self.jd_summary,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "salary_range": self.salary_range,
            "location": self.location,
            "remote": self.remote,
            "stage": self.stage.value if isinstance(self.stage, Stage) else self.stage,
            "fit_score": self.fit_score,
            "quality_score": self.quality_score,
            "match_score": self.match_score,
            "hiring_manager_id": self.hiring_manager_id,
            "tailored_resume_tex": self.tailored_resume_tex,
            "tailored_resume_pdf": self.tailored_resume_pdf,
            "cover_note": self.cover_note,
            "applied_at": self.applied_at.isoformat() if self.applied_at else None,
            "application_receipt": self.application_receipt,
            "tailor_draft": self.tailor_draft,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
        }


def is_apply_ready(lead: Lead) -> bool:
    return lead.stage == Stage.SAVED and bool(lead.tailored_resume_pdf)


@dataclass
class Company:
    name: str
    id: str = field(default_factory=lambda: str(uuid4()))
    funding_stage: str | None = None
    tech_stack: list[str] = field(default_factory=list)
    team_size: str | None = None
    recent_news: list[dict[str, Any]] = field(default_factory=list)
    glassdoor_score: float | None = None
    red_flags: list[str] = field(default_factory=list)
    researched_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "funding_stage": self.funding_stage,
            "tech_stack": self.tech_stack,
            "team_size": self.team_size,
            "recent_news": self.recent_news,
            "glassdoor_score": self.glassdoor_score,
            "red_flags": self.red_flags,
            "researched_at": self.researched_at.isoformat() if self.researched_at else None,
        }


@dataclass
class HiringManager:
    name: str
    lead_id: str
    id: str = field(default_factory=lambda: str(uuid4()))
    title: str | None = None
    linkedin_url: str | None = None
    twitter_url: str | None = None
    last_active: str | None = None
    found_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "lead_id": self.lead_id,
            "name": self.name,
            "title": self.title,
            "linkedin_url": self.linkedin_url,
            "twitter_url": self.twitter_url,
            "last_active": self.last_active,
            "found_at": self.found_at.isoformat() if self.found_at else None,
        }
