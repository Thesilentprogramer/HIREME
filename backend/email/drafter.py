from __future__ import annotations

from backend.agents.llm_port import LlmPort
from backend.domain import Lead
from backend.profile.models import UserProfile


async def draft_follow_up_email(
    *,
    lead: Lead,
    profile: UserProfile,
    llm: LlmPort,
    thread_snippet: str = "",
) -> str:
    data = await llm.complete_json(
        "Write a concise professional job application follow-up email. Output JSON: {subject, body}.",
        (
            f"Candidate: {profile.name}\n"
            f"Role: {lead.role} at {lead.company}\n"
            f"Prior thread: {thread_snippet[:800]}\n"
            "Tone: direct, specific, no clichés."
        ),
    )
    subject = data.get("subject") or f"Following up — {lead.role} at {lead.company}"
    body = data.get("body") or data.get("content") or ""
    if isinstance(body, dict):
        body = body.get("text", "")
    return f"Subject: {subject}\n\n{body}".strip()
