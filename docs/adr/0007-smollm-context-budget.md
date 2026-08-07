# ADR-0007: SmolLM lazy summarise + ContextBudget enrich

## Status

Accepted (supersedes timing in ADR-0003)

## Context

Architecture review found summariser-on-scrape and fat single enrich prompts as Strong friction. Grilling locked SmolLM for JD summarise only, NVIDIA for enrich, lazy-on-open, ContextBudget, and split company/HM calls.

## Decision

1. ScrapeRun never calls SummariserPort / LlmPort (`summariser=None`).
2. `POST /api/leads/{id}/summarise` runs Ollama SmolLM 1.7B (OpenAI-compatible) on first card open; extractive fallback if Ollama is down.
3. Enrichment uses ContextBudget and two NVIDIA calls: `enrich_company` (cached by name) + `enrich_hiring_manager` (per lead).
4. Composition root wires AgentReachClient, LlmPort, SummariserPort once in FastAPI lifespan.

## Consequences

- ADR-0003’s “summarise on every new lead” timing is replaced by lazy-on-open.
- Paid NVIDIA tokens drop via budgets + company cache.
- Docker Ollama is a prerequisite for best summaries; app still runs without it.
