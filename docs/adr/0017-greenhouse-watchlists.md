# ADR-0017: Greenhouse watchlists via public API

## Status

Accepted — 2026-07-23

## Context

PRD describes “company careers” scraping via a configured target list. Greenhouse boards expose a public JSON API (`boards-api.greenhouse.io`) without auth — preferable to fragile Jina board-page scraping.

## Decision

1. Store watchlist as `careers_boards` in `app_settings.json`: `[{vendor, token, label}]`.
2. `backend/scrapers/greenhouse.py` fetches and normalizes jobs.
3. `boards_run` intakes through existing QualityGate + SQLite dedup.
4. Manual `POST /api/agents/boards-scrape` + optional scheduler job (`boards_enabled`).
5. Setup UI: add/remove boards, poll now, schedule toggle.

## Consequences

- Only Greenhouse in v1; Lever/Ashby can reuse the same `careers_boards` shape.
- Keyword filter soft-falls back to all jobs if profile terms match nothing.
