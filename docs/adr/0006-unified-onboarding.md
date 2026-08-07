# ADR-0006: Unified onboarding with skippable auth

## Status

Accepted

## Context

LinkedIn, X, and Reddit need Agent-Reach login/cookies. Setting each up separately in Settings is fragmented. Users also want web boards to work without social auth.

## Decision

- First-run **Onboarding** wizard: install Agent-Reach → doctor → optional LinkedIn/X/Reddit auth instructions.
- Auth steps are **skippable** (“Continue with what’s ready”).
- Persist state in `~/.job-intelligence-os/onboarding.json`.
- Unhealthy channels are skipped at scrape time; wizard can be reopened from Setup.

## Consequences

- No in-app QR/browser automation in this slice — CLI/Agent instructions only.
- Scrape works with partial setup (web platforms).
