from __future__ import annotations

import pytest

from backend.domain import Stage
from backend.email.classifier import extract_sender_domain, match_message_to_lead
from backend.email.stage_rules import apply_stage_rules, keyword_classify
from backend.domain import Lead


def test_keyword_classify_prd_labels():
    assert keyword_classify("Thanks for applying", "We received your application") == "applied_confirm"
    assert keyword_classify("Interview invite", "Please schedule a call") == "interview_invite"
    assert keyword_classify("Update", "Unfortunately we are not moving forward") == "rejection"


def test_apply_stage_rules_forward_only():
    result = apply_stage_rules(
        current_stage=Stage.INTERVIEW,
        classification="screening",
        confidence=0.9,
    )
    assert result.requires_review is True
    assert result.auto_apply is False
    assert "downgrade" in result.reason


def test_apply_stage_rules_auto_rejection():
    result = apply_stage_rules(
        current_stage=Stage.APPLIED,
        classification="rejection",
        confidence=0.8,
    )
    assert result.auto_apply is True
    assert result.stage == Stage.REJECTED


def test_applied_without_receipt_needs_review():
    result = apply_stage_rules(
        current_stage=Stage.SAVED,
        classification="applied_confirm",
        confidence=0.9,
        has_application_receipt=False,
    )
    assert result.requires_review is True
    assert result.auto_apply is False


def test_extract_sender_domain():
    assert extract_sender_domain("Jobs <noreply@stripe.com>") == "stripe.com"
    assert extract_sender_domain("careers@mail.acme.io") == "acme.io"


def test_match_by_domain():
    lead = Lead(
        company="Stripe",
        role="Engineer",
        source_platform="url",
        source_url="https://example.com/1",
        jd_raw="x " * 30,
    )
    msg = {"from": "Talent <jobs@stripe.com>", "subject": "Update", "snippet": "Hi"}
    assert match_message_to_lead(msg, [lead]) is lead
