# ADR-0012: App settings UI + native-only social scrape

## Status

Accepted

## Context

Users wanted env configuration in Setup (not `.env` editing), native LinkedIn/X/Reddit scraping, and UI-managed platform toggles. Prior work used Exa/Jina for all platforms including social.

## Decision

1. **app_settings.json** in `{data_dir}` stores user-facing settings; **UI values override `.env`** when set.
2. **GET/PATCH `/api/settings/app`** — secrets masked on read; PATCH reloads runtime LLM/summariser config.
3. **Native platforms** (`linkedin`, `twitter`, `reddit`) use Agent-Reach CLI `search --channel=...` only — no Exa fallback.
4. **Web boards** continue via Exa/Jina `FetchClient`.
5. Platform enablement: per-platform toggles in Setup + onboarding “Job sources” step.

## Consequences

- Sidecar must restart or PATCH app settings to pick up some infra changes; API keys apply immediately on PATCH.
- Native scrape quality depends on Agent-Reach channel health and cookies.
- `SOURCE_PLATFORMS` env is fallback until user saves platform toggles in UI.

## References

- ADR-0008 (Exa/Jina for web boards)
- ADR-0011 (scheduled match)
