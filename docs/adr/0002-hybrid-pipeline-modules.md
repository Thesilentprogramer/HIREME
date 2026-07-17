# ADR-0002: Hybrid pipeline module depth

## Status

Accepted

## Context

The scraper pipeline has several steps: fetch, normalise, dedup, quality gate, summarise, persist. We could make each step a public module, collapse everything into one file, or split by change frequency.

## Decision

Use a **hybrid** layout:

- **LeadIntake** — deep orchestrator behind one public interface (`intake(...)`). Normaliser and deduplicator are internal.
- **QualityGate** — separate module with a narrow `evaluate` interface (rules change independently).
- **PlatformScraper** adapters — one per platform behind a shared port; SourceRouter selects them.

## Consequences

- Tests attach at three seams: scraper adapters, QualityGate, LeadIntake.
- Adding a platform does not touch intake orchestration.
- Adding a gate rule does not touch scrapers or persistence.
- Avoids a chain of shallow pass-through modules.
