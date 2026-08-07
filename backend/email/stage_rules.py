from __future__ import annotations

from dataclasses import dataclass

from backend.domain import Stage

# PRD taxonomy → kanban stage
CLASSIFICATION_STAGE: dict[str, Stage] = {
    "applied_confirm": Stage.APPLIED,
    "recruiter_reach": Stage.SCREENING,
    "screening": Stage.SCREENING,
    "interview_invite": Stage.INTERVIEW,
    "interview": Stage.INTERVIEW,
    "offer": Stage.OFFER,
    "rejection": Stage.REJECTED,
    "rejected": Stage.REJECTED,
    "applied": Stage.APPLIED,
}

# Forward-only pipeline order (rejected/closed are terminal side paths)
STAGE_ORDER: dict[Stage, int] = {
    Stage.SAVED: 0,
    Stage.APPLIED: 1,
    Stage.SCREENING: 2,
    Stage.INTERVIEW: 3,
    Stage.OFFER: 4,
    Stage.REJECTED: 5,
    Stage.CLOSED: 6,
}

DEFAULT_CONFIDENCE_THRESHOLD = 0.6


@dataclass(frozen=True)
class StageRuleResult:
    classification: str
    stage: Stage | None
    confidence: float
    reason: str
    requires_review: bool
    auto_apply: bool


def keyword_classify(subject: str, snippet: str) -> str:
    text = f"{subject} {snippet}".lower()
    if any(
        w in text
        for w in (
            "unfortunately",
            "not moving forward",
            "rejected",
            "regret to inform",
            "other candidates",
        )
    ):
        return "rejection"
    if any(w in text for w in ("offer", "compensation package", "welcome aboard")):
        return "offer"
    if any(
        w in text
        for w in (
            "interview",
            "schedule a call",
            "next round",
            "invite you to",
            "interview invite",
        )
    ):
        return "interview_invite"
    if any(w in text for w in ("screening", "phone screen", "assessment", "take-home")):
        return "screening"
    if any(
        w in text
        for w in (
            "thank you for applying",
            "application received",
            "we received your application",
            "thanks for your application",
        )
    ):
        return "applied_confirm"
    if any(w in text for w in ("recruiter", "talent partner", "reaching out about your")):
        return "recruiter_reach"
    return "generic"


def resolve_stage(classification: str) -> Stage | None:
    return CLASSIFICATION_STAGE.get(classification.lower())


def apply_stage_rules(
    *,
    current_stage: Stage | str,
    classification: str,
    confidence: float,
    has_application_receipt: bool = False,
    threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> StageRuleResult:
    """Deterministic stage decision on top of LLM/keyword classification."""
    classification = classification.lower().strip() or "generic"
    stage = resolve_stage(classification)

    if stage is None:
        return StageRuleResult(
            classification=classification,
            stage=None,
            confidence=confidence,
            reason="unmapped classification",
            requires_review=False,
            auto_apply=False,
        )

    try:
        current = current_stage if isinstance(current_stage, Stage) else Stage(str(current_stage))
    except ValueError:
        current = Stage.SAVED

    # Rejection can always apply (side path)
    if stage == Stage.REJECTED:
        if confidence < threshold:
            return StageRuleResult(
                classification=classification,
                stage=stage,
                confidence=confidence,
                reason="low confidence rejection",
                requires_review=True,
                auto_apply=False,
            )
        return StageRuleResult(
            classification=classification,
            stage=stage,
            confidence=confidence,
            reason="rejection",
            requires_review=False,
            auto_apply=True,
        )

    # Block applied without receipt (match manual PATCH /stage guard)
    if stage == Stage.APPLIED and not has_application_receipt and current == Stage.SAVED:
        return StageRuleResult(
            classification=classification,
            stage=stage,
            confidence=confidence,
            reason="applied requires application receipt",
            requires_review=True,
            auto_apply=False,
        )

    # Forward-only (except already rejected/closed)
    if current not in (Stage.REJECTED, Stage.CLOSED):
        if STAGE_ORDER.get(stage, 0) < STAGE_ORDER.get(current, 0):
            return StageRuleResult(
                classification=classification,
                stage=stage,
                confidence=confidence,
                reason=f"would downgrade {current.value} → {stage.value}",
                requires_review=True,
                auto_apply=False,
            )

    if confidence < threshold:
        return StageRuleResult(
            classification=classification,
            stage=stage,
            confidence=confidence,
            reason="below confidence threshold",
            requires_review=True,
            auto_apply=False,
        )

    return StageRuleResult(
        classification=classification,
        stage=stage,
        confidence=confidence,
        reason="auto-stage",
        requires_review=False,
        auto_apply=True,
    )
