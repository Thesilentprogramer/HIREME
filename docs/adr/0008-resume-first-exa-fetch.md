# ADR-0008: Resume-first discovery + Exa/Jina fetch

## Status

Accepted (2026-07-22)

## Context

- Agent-Reach v1.5 is an installer/router CLI (`setup|install|doctor|…`), not a `search`/`read` tool.
- Users want resume-first onboarding: upload → parse → match jobs → LaTeX tailor → assisted apply.
- macOS Keychain prompts blocked native LinkedIn/X/Reddit channels.

## Decision

1. **Agent-Reach** remains for `install` + `doctor` only.
2. **Job fetch** uses Exa API (when `EXA_API_KEY` set) with Jina search/read fallback.
3. **Onboarding** starts with resume upload; Agent-Reach doctor is optional step 3.
4. **Discovery** is profile-driven via `POST /api/agents/match` with token-overlap ranking (LanceDB later).
5. **LaTeX tailor** generates per-lead `.tex` + optional PDF via `latexmk`/`pdflatex`.
6. **Apply** is assisted (open URL, download PDF, mark applied) — no silent auto-submit.

## Consequences

- `backend/scrapers/fetch_client.py` replaces broken CLI search paths.
- `apply_url`, `match_score`, `tailored_resume_*` persisted on leads.
- PRD non-goals updated: LaTeX tailor + assisted apply allowed; headless auto-submit still out of scope.
