# ADR-0015: Triple-draft outreach (manual send)

## Status

Accepted — 2026-07-23

## Context

PRD Agent 3 requires three outreach drafts per lead: LinkedIn DM (≤300 chars), cold email (≤150 words), and recruiter note (≤100 words). Follow-up email drafting (Agent 5 / Gmail) already existed as `draft_type="email"`. We need a separate outreach path that reuses `outreach_drafts` without conflating cold outreach and follow-ups.

## Decision

1. Add `backend/outreach/drafter.py` for Agent 3 triple drafts via `LlmPort.complete_json`.
2. Persist with `draft_type` values `linkedin_dm`, `cold_email`, `recruiter_note`. Keep `email` for follow-ups.
3. Expose `POST /api/agents/draft`, list/edit/mark-sent routes; send remains manual (copy + mark sent).
4. UI: LeadDetailPanel tabs + Outreach pending queue page; enable Outreach nav.

## Consequences

- Manual send avoids LinkedIn/Gmail write scopes and ToS risk.
- Length limits enforced server-side with trim + one LLM retry.
- `outreach_sent` metric counts rows with `sent=1`.
