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

## v0.2 scope

- Agent-Reach sole scrape path (config-mapped platforms)
- Onboarding wizard (install → doctor → skippable auth)
- Kanban + detail panel with lazy enrichment (NVIDIA LlmPort)
- Local / noop JD summariser

```bash
npm run sidecar
npm run dev
```
