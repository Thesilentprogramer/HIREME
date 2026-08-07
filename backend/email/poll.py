from __future__ import annotations

import uuid
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.db.ports import LeadStore
from backend.domain import Stage
from backend.email.classifier import classify_email, match_message_to_lead
from backend.email.drafter import draft_follow_up_email
from backend.email.gmail import GmailClient
from backend.email.stage_rules import apply_stage_rules
from backend.profile.models import UserProfile


async def poll_and_classify(
    *,
    gmail: GmailClient,
    store: LeadStore,
    llm: LlmPort,
    max_messages: int = 15,
) -> dict[str, Any]:
    messages = await gmail.list_recent_messages(max_results=max_messages)
    leads = await store.list_all()
    matched: list[dict[str, Any]] = []
    skipped_dup = 0
    review_count = 0

    for msg in messages:
        message_id = str(msg.get("id") or "")
        thread_id = str(msg.get("thread_id") or message_id)
        if message_id and await store.email_match_exists(message_id):
            skipped_dup += 1
            continue

        lead = match_message_to_lead(msg, leads)
        if not lead:
            continue

        result = await classify_email(
            subject=msg.get("subject", ""),
            snippet=msg.get("snippet", ""),
            company=lead.company,
            role=lead.role,
            llm=llm,
        )
        rule = apply_stage_rules(
            current_stage=lead.stage,
            classification=result["classification"],
            confidence=float(result.get("confidence") or 0),
            has_application_receipt=bool(lead.application_receipt),
        )

        stage_updated: str | None = None
        if rule.auto_apply and rule.stage is not None:
            try:
                await store.update_stage(lead.id, rule.stage)
                stage_updated = rule.stage.value
            except ValueError:
                pass
        elif rule.requires_review:
            review_count += 1
            stage_updated = None

        await store.upsert_email_match(
            lead_id=lead.id,
            gmail_thread_id=thread_id,
            classification=rule.classification,
            stage_updated_to=stage_updated,
            gmail_message_id=message_id or None,
            subject=msg.get("subject"),
            snippet=msg.get("snippet"),
            confidence=rule.confidence,
            requires_review=rule.requires_review,
        )
        matched.append(
            {
                "lead_id": lead.id,
                "company": lead.company,
                "subject": msg.get("subject"),
                "classification": rule.classification,
                "stage": stage_updated or (rule.stage.value if rule.stage else None),
                "confidence": rule.confidence,
                "requires_review": rule.requires_review,
                "reason": rule.reason,
            }
        )

    return {
        "polled": len(messages),
        "matched": len(matched),
        "skipped_duplicates": skipped_dup,
        "needs_review": review_count,
        "results": matched,
    }


async def draft_email_for_lead(
    *,
    lead_id: str,
    store: LeadStore,
    profile: UserProfile,
    llm: LlmPort,
) -> dict[str, Any]:
    lead = await store.get(lead_id)
    if not lead:
        return {"ok": False, "error": "lead not found"}
    thread = await store.get_email_matches(lead_id)
    snippet = ""
    if thread:
        snippet = str(thread[0].get("snippet") or thread[0].get("subject") or "")
    content = await draft_follow_up_email(
        lead=lead, profile=profile, llm=llm, thread_snippet=snippet
    )
    draft_id = str(uuid.uuid4())
    await store.upsert_outreach_draft(
        draft_id=draft_id,
        lead_id=lead_id,
        draft_type="email",
        content=content,
    )
    return {"ok": True, "draft_id": draft_id, "content": content}
