# ADR-0010: Drafter-reviewer tailor with approval gate

## Status

Accepted

## Context

HIREME tailors LaTeX résumés per job via a single LLM pass ([`backend/resume/tailor.py`](../backend/resume/tailor.py)). The open-source [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) project uses a **drafter-reviewer** pattern in `/apply`: one agent drafts, a second critiques, the drafter revises, then PDFs compile.

We chose not to fork ai-job-search (Claude Code slash commands + file-based tracker). We borrow the **pattern** while keeping the FastAPI + React workbench.

Grilled decisions:

- Always run drafter → reviewer → revise on every tailor
- User must **approve** structured draft before PDF is saved
- User can **regenerate** with optional guidance note

## Decision

1. `POST /api/leads/{id}/tailor-resume` runs the 2-pass pipeline and stores `tailor_draft_json` on the lead (no PDF).
2. `POST .../tailor-resume/approve` compiles LaTeX from the draft, sets `tailored_resume_*`, clears draft.
3. `POST .../tailor-resume/regenerate` re-runs the pipeline with optional `user_note`.
4. `is_apply_ready` still requires `tailored_resume_pdf` (approved output only).

## Consequences

- Tailor is slower (3 LLM calls) but higher quality and aligned with ai-job-search honesty rules (no fabricated skills).
- Breaking change: UI must call approve after tailor; PDF is not immediate.
- Future: ATS `pdftotext` verification loop (ai-job-search step 7) can run on approve.

## References

- ai-job-search `/apply` workflow (draft → reviewer → revise → compile)
- HIREME plan: Borrow ai-job-search Patterns (grilling session)
