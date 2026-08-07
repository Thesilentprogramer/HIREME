# ADR-0018: Signals feed as separate discovery layer

## Status

Accepted — 2026-07-23 · Updated 2026-08-07 (freshness + rate limits + X Following timeline)

## Context

Users want a Tal-style hiring feed from LinkedIn, X, and Reddit. Auto-intaking every post into the pipeline creates noise. Discovery and pipeline tracking should be separate.

Evergreen “hiring” spam and OpenCLI rate limits made refresh feel stuck on old posts. Global `twitter search` also missed the denser hiring stream on a user’s **Following** timeline.

## Decision

1. Persist posts in `feed_posts` (dedupe by `source_url`).
2. Refresh on Signals open + manual Refresh via OpenCLI native search; respect Setup platform toggles.
3. **Apply** opens the post URL only; **Save to pipeline** runs intake + summarise/enrich and links `lead_id`.
4. **Dismiss** hides permanently and blocks resurfacing.
5. Distinct from PRD intelligence feed (agent event WebSocket) — that remains future work.
6. **Freshness (48h):** ingest drops dated hits older than 48h; undated hits capped at 5/platform; refresh auto-dismisses feed rows older than 48h (`posted_at` else `fetched_at`). Relative phrases (“Listed 2 days ago”) are parsed into `posted_at`.
7. **Rate limits:** sequential platforms; on rate-limit/429 sleep 60s and retry once; still failing → pause that platform 15m in `signals_state.json`; in-process lock rejects concurrent refresh.
8. **Queries:** round-robin one profile role per refresh; short `{role} hiring {location}` template.
9. **X / LinkedIn discovery:** use Chrome session (`whoami`); primary source home timeline (`twitter timeline --type following` / `linkedin timeline`, limit 50); soft keyword gate (hiring / SDE / engineer / apply / AI engineer / intern / #hiring / round-robin role); jobs/search backfill only if fewer than 8 timeline hits kept. No Setup username field.

## Consequences

- Signals bias toward recent hiring chatter; quiet feeds after a purge are expected when sources are stale.
- Partial refresh (some platforms paused) surfaces in the Signals status line.
- X quality depends on who you follow and being logged into Chrome.
- Match/scrape Jina/doctor health is out of scope for this ADR layer.
