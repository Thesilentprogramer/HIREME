from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class UserProfile:
    name: str = ""
    email: str = ""
    phone: str = ""
    summary: str = ""
    skills: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    years_experience: int | None = None
    education: list[str] = field(default_factory=list)
    experience_bullets: list[str] = field(default_factory=list)
    resume_filename: str | None = None
    resume_text: str = ""
    parsed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "summary": self.summary,
            "skills": self.skills,
            "roles": self.roles,
            "keywords": self.keywords,
            "locations": self.locations,
            "years_experience": self.years_experience,
            "education": self.education,
            "experience_bullets": self.experience_bullets,
            "resume_filename": self.resume_filename,
            "resume_text": self.resume_text[:500] + "…" if len(self.resume_text) > 500 else self.resume_text,
            "parsed_at": self.parsed_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UserProfile:
        return cls(
            name=str(data.get("name") or ""),
            email=str(data.get("email") or ""),
            phone=str(data.get("phone") or ""),
            summary=str(data.get("summary") or ""),
            skills=list(data.get("skills") or []),
            roles=list(data.get("roles") or []),
            keywords=list(data.get("keywords") or []),
            locations=list(data.get("locations") or []),
            years_experience=data.get("years_experience"),
            education=list(data.get("education") or []),
            experience_bullets=list(data.get("experience_bullets") or []),
            resume_filename=data.get("resume_filename"),
            resume_text=str(data.get("resume_text") or ""),
            parsed_at=data.get("parsed_at"),
        )

    def is_ready(self) -> bool:
        return bool(self.resume_text.strip() and (self.roles or self.skills or self.keywords))
