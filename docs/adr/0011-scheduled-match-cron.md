# ADR-0011: Scheduled match cron (interval)

## Status

Accepted

## Context

[JobAssist](https://jobassist.com/) and similar products surface **daily AI-validated job matches**. HIREME already has on-demand `match_run` but no background scheduling. Users grilled for:

- Match only (not Gmail/scrape in v1)
- Interval-based schedule, default **12 hours**
- Full Setup UI: enable/disable, 6h/12h/24h, last/next run

## Decision

- Persist settings in `{data_dir}/scheduler.json`
- Run `APScheduler` `IntervalTrigger` inside the FastAPI sidecar lifespan
- Job calls existing `match_run` when profile is ready
- Expose `GET/PATCH /api/settings/scheduler` and include status in bootstrap
- New `SettingsView` on Setup nav (separate from onboarding wizard; "Edit profile" opens wizard)

## Consequences

- Cron only runs while sidecar is active (local-first; document clearly in UI)
- No push notifications when new matches arrive
- Future: Gmail poll on schedule, scrape boards, optional macOS launchd helper

## References

- JobAssist daily match feed
- ARCHITECTURE.md planned APScheduler section
