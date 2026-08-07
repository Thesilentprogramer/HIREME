from __future__ import annotations

import re
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.domain import Company, HiringManager, Lead
from backend.profile.models import UserProfile

OUTREACH_DRAFT_TYPES = ("linkedin_dm", "cold_email", "recruiter_note")

SYSTEM_PROMPT = """You are an outreach specialist for senior engineers.
Write direct, specific, non-cringe outreach. Reference something real about the company.
Never use "I hope this finds you well", "reaching out", or "circling back".
The goal is one reply, not a relationship.

Output JSON only with keys:
- linkedin_dm: string, max 300 characters
- cold_email: {subject: string, body: string}, body max 150 words
- recruiter_note: string, max 100 words"""

LINKEDIN_MAX_CHARS = 300
COLD_EMAIL_MAX_WORDS = 150
RECRUITER_MAX_WORDS = 100


def word_count(text: str) -> int:
    return len(re.findall(r"\S+", text.strip()))


def format_cold_email(data: dict[str, Any] | str) -> str:
    if isinstance(data, str):
        return data.strip()
    subject = str(data.get("subject") or "")
    body = data.get("body") or data.get("content") or ""
    if isinstance(body, dict):
        body = body.get("text", "")
    body = str(body).strip()
    if subject:
        return f"Subject: {subject}\n\n{body}".strip()
    return body


def _fallback_drafts(lead: Lead, profile: UserProfile) -> dict[str, str]:
    name = profile.name or "I"
    company = lead.company
    role = lead.role
    return {
        "linkedin_dm": (
            f"Hi — {name} here. Your {role} opening at {company} lines up with my "
            f"background. Open to a quick chat?"
        )[:LINKEDIN_MAX_CHARS],
        "cold_email": format_cold_email(
            {
                "subject": f"{role} at {company}",
                "body": (
                    f"I'm {name} and interested in the {role} role at {company}. "
                    f"My experience maps well to what you're building. "
                    f"Would you have 15 minutes this week?"
                ),
            }
        ),
        "recruiter_note": (
            f"Interested in {role} at {company}. Strong fit on stack and scope. "
            f"Happy to share a tailored résumé."
        ),
    }


def _build_user_prompt(
    *,
    lead: Lead,
    profile: UserProfile,
    company: Company | None,
    hm: HiringManager | None,
) -> str:
    parts = [
        f"Candidate: {profile.name}",
        f"Headline/summary: {profile.summary or profile.resume_text[:400]}",
        f"Skills: {', '.join(profile.skills[:12])}",
        f"Role: {lead.role} at {lead.company}",
        f"Location: {lead.location or 'unspecified'}",
        f"JD summary: {lead.jd_summary or lead.jd_raw[:1200]}",
    ]
    if company:
        parts.append(f"Company funding: {company.funding_stage or 'unknown'}")
        if company.tech_stack:
            parts.append(f"Tech stack: {', '.join(company.tech_stack[:10])}")
        if company.recent_news:
            headlines = [
                n.get("headline", "") for n in company.recent_news[:3] if isinstance(n, dict)
            ]
            parts.append(f"Recent news: {'; '.join(h for h in headlines if h)}")
    if hm:
        parts.append(f"Hiring manager: {hm.name}, {hm.title or ''}")
    return "\n".join(parts)


def validate_and_trim(
    drafts: dict[str, Any],
    *,
    lead: Lead,
    profile: UserProfile,
) -> dict[str, str]:
    dm = str(drafts.get("linkedin_dm") or "").strip()
    if len(dm) > LINKEDIN_MAX_CHARS:
        dm = dm[:LINKEDIN_MAX_CHARS].rsplit(" ", 1)[0].strip() or dm[:LINKEDIN_MAX_CHARS]

    cold = drafts.get("cold_email", "")
    cold_text = format_cold_email(cold) if isinstance(cold, (dict, str)) else ""
    body_match = re.search(r"\n\n(.*)$", cold_text, re.DOTALL)
    body = body_match.group(1) if body_match else cold_text
    if word_count(body) > COLD_EMAIL_MAX_WORDS:
        words = body.split()
        body = " ".join(words[:COLD_EMAIL_MAX_WORDS])
        subject_line = cold_text.split("\n\n", 1)[0] if "\n\n" in cold_text else ""
        cold_text = (
            f"{subject_line}\n\n{body}".strip()
            if subject_line.startswith("Subject:")
            else body
        )

    note = str(drafts.get("recruiter_note") or "").strip()
    if word_count(note) > RECRUITER_MAX_WORDS:
        note = " ".join(note.split()[:RECRUITER_MAX_WORDS])

    if not dm or not cold_text or not note:
        fallback = _fallback_drafts(lead, profile)
        dm = dm or fallback["linkedin_dm"]
        cold_text = cold_text or fallback["cold_email"]
        note = note or fallback["recruiter_note"]

    return {
        "linkedin_dm": dm,
        "cold_email": cold_text,
        "recruiter_note": note,
    }


async def draft_outreach_triple(
    *,
    lead: Lead,
    profile: UserProfile,
    llm: LlmPort,
    company: Company | None = None,
    hm: HiringManager | None = None,
) -> dict[str, str]:
    user_prompt = _build_user_prompt(lead=lead, profile=profile, company=company, hm=hm)
    data = await llm.complete_json(SYSTEM_PROMPT, user_prompt)

    cold_raw = data.get("cold_email") if isinstance(data, dict) else {}
    raw_drafts = {
        "linkedin_dm": str(data.get("linkedin_dm") or "") if isinstance(data, dict) else "",
        "cold_email": format_cold_email(cold_raw if cold_raw else ""),
        "recruiter_note": str(data.get("recruiter_note") or "") if isinstance(data, dict) else "",
    }
    validated = validate_and_trim(raw_drafts, lead=lead, profile=profile)

    needs_retry = (
        len(validated["linkedin_dm"]) > LINKEDIN_MAX_CHARS
        or word_count(validated["recruiter_note"]) > RECRUITER_MAX_WORDS
    )
    if needs_retry:
        retry = await llm.complete_json(
            SYSTEM_PROMPT + "\nIMPORTANT: Strictly respect character and word limits.",
            user_prompt + "\n\nPrevious draft was too long. Shorten all three outputs.",
        )
        if isinstance(retry, dict):
            validated = validate_and_trim(
                {
                    "linkedin_dm": str(retry.get("linkedin_dm") or validated["linkedin_dm"]),
                    "cold_email": format_cold_email(
                        retry.get("cold_email") or validated["cold_email"]
                    ),
                    "recruiter_note": str(
                        retry.get("recruiter_note") or validated["recruiter_note"]
                    ),
                },
                lead=lead,
                profile=profile,
            )

    return validated
