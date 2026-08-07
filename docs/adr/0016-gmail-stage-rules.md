# ADR-0016: Gmail stage rules module

## Status

Accepted — 2026-07-23

## Context

Email classification auto-staged leads with a simple keyword map and 0.6 confidence cutoff. That missed PRD taxonomy (`applied_confirm`, `recruiter_reach`, `interview_invite`), allowed stage downgrades, and could set `applied` without an application receipt.

## Decision

1. Add `backend/email/stage_rules.py` — deterministic rules (QualityGate-style) over LLM/keyword classification.
2. PRD taxonomy mapping + forward-only transitions + applied-receipt guard.
3. Dedup by `gmail_message_id`; store subject/snippet/confidence/`requires_review` on `email_matches`.
4. Sender-domain matching before substring match.
5. Optional scheduled email poll (`email_poll_enabled` in scheduler.json).
6. Email UI surfaces review queue with approve/dismiss.

## Consequences

- Low-confidence or downgrade signals go to review instead of silent stage changes.
- Existing DBs get new email_matches columns via migrate.
