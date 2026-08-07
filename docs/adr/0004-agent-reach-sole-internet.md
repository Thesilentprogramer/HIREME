# ADR-0004: Agent-Reach as sole internet layer

## Status

Accepted

## Context

v0.1 shipped a Wellfound-specific Exa/Jina adapter. The product requires many job boards (LinkedIn, X, Reddit, Wellfound, Workatastartup, Indeed, Instahyre, Job24x, Jobfound). Re-implementing each as a custom scraper duplicates Agent-Reach’s job.

## Decision

- Agent-Reach CLI is the **only** internet fetch path (`AgentReachClient`).
- Platforms are a **config map** (native vs web + domains + query templates), not separate scraper classes.
- Delete peer HTTP scrapers (e.g. Wellfound Exa adapter).

## Consequences

- SourceRouter becomes thin orchestration over AgentReachClient.
- LinkedIn/X/Reddit need Agent-Reach channel health; web boards use domain-scoped search.
- Tests mock the CLI client, not platform HTTP APIs.
