from __future__ import annotations

import re
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.email.stage_rules import keyword_classify, resolve_stage

CLASSIFY_SYSTEM = """Classify job application emails.
Output JSON only:
- classification: one of applied_confirm, recruiter_reach, screening, interview_invite, offer, rejection, generic
- confidence: 0-1 float
- stage_suggestion: same as classification or a kanban stage name
"""


def extract_sender_domain(from_header: str) -> str | None:
    """Extract domain from From header (handles Name <email@domain>)."""
    if not from_header:
        return None
    match = re.search(r"[\w.+-]+@([\w.-]+\.[a-zA-Z]{2,})", from_header)
    if not match:
        return None
    domain = match.group(1).lower()
    # Strip common mail subdomains
    for prefix in ("mail.", "email.", "careers.", "jobs.", "noreply.", "no-reply."):
        if domain.startswith(prefix):
            domain = domain[len(prefix) :]
    return domain


def _company_matches_domain(company: str, domain: str) -> bool:
    """Heuristic: company slug appears in domain (e.g. Stripe → stripe.com)."""
    slug = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    if len(slug) < 3:
        return False
    domain_core = domain.split(".")[0]
    return slug in domain_core or domain_core in slug


async def classify_email(
    *,
    subject: str,
    snippet: str,
    company: str,
    role: str,
    llm: LlmPort,
) -> dict[str, Any]:
    keyword = keyword_classify(subject, snippet)
    data = await llm.complete_json(
        CLASSIFY_SYSTEM,
        f"Company: {company}\nRole: {role}\nSubject: {subject}\nBody: {snippet[:1500]}",
    )
    classification = str(
        (data.get("classification") if isinstance(data, dict) else None) or keyword
    ).lower()
    confidence = float((data.get("confidence") if isinstance(data, dict) else None) or 0.5)
    # Prefer keyword when LLM returns generic but keywords are specific
    if classification == "generic" and keyword != "generic":
        classification = keyword
        confidence = max(confidence, 0.55)

    stage = resolve_stage(classification)
    stage_hint = str(
        (data.get("stage_suggestion") if isinstance(data, dict) else None) or classification
    ).lower()
    if stage is None:
        stage = resolve_stage(stage_hint)

    return {
        "classification": classification,
        "confidence": confidence,
        "stage": stage.value if stage else None,
    }


def match_message_to_lead(
    message: dict[str, Any],
    leads: list[Any],
    *,
    company_aliases: dict[str, str] | None = None,
) -> Any | None:
    """Match by sender domain first, then company/role substring."""
    from_hdr = str(message.get("from") or "")
    domain = extract_sender_domain(from_hdr)
    haystack = (
        f"{message.get('subject', '')} {message.get('snippet', '')} {from_hdr}"
    ).lower()

    if domain:
        for lead in leads:
            company = lead.company or ""
            if _company_matches_domain(company, domain):
                return lead
            if company_aliases:
                alias = company_aliases.get(company.lower())
                if alias and (alias in domain or _company_matches_domain(alias, domain)):
                    return lead

    for lead in leads:
        company = (lead.company or "").lower()
        role = (lead.role or "").lower()
        if company and company in haystack:
            return lead
        if role and len(role) > 4 and role in haystack:
            return lead
    return None
