# Job Intelligence OS

Local-first agentic workbench for job search: scrape → intake → pipeline → decide.

## Quick start

```bash
# Frontend deps
npm install

# Python deps
uv sync --dev

# Env
cp .env.example .env

# Sidecar only
npm run sidecar

# Frontend only (separate terminal)
npm run dev

# Full desktop (requires Rust toolchain)
# curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
npm run tauri:dev
```

Sidecar binds to `http://127.0.0.1:8472`.

## Docs

- [PRD](PRD.md)
- [Architecture](ARCHITECTURE.md)
- [Development](DEVELOPMENT.md)
- [Domain glossary](CONTEXT.md)
- [ADRs](docs/adr/)

## v0.1 scope

- Wellfound scraper adapter
- LeadIntake (normalise → dedup → QualityGate → summarise → SQLite)
- Local / noop summariser behind `SummariserPort`
- Lead list UI + Scrape now
