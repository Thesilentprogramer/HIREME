# ADR-0009: Gmail via direct OAuth API (not MCP)

## Status

Accepted (2026-07-22)

## Context

PRD v0.2 specified Gmail MCP for inbox polling. User chose direct Google OAuth + Gmail REST API in sidecar for simpler local dev (no separate MCP server).

## Decision

- OAuth flow: `GET /oauth/google/start` → Google consent → `GET /oauth/google/callback`
- Tokens stored at `~/.job-intelligence-os/gmail_tokens.json`
- Poll via Gmail API `users.messages.list` every manual trigger (`POST /api/email/poll`)
- LLM classifies threads; high-confidence matches auto-update lead stage
- Draft emails stored in `outreach_drafts` — send remains manual

## Consequences

- Requires `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` in `.env`
- PRD/ARCHITECTURE Gmail MCP references superseded for v0.2 implementation
