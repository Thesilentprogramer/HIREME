# ADR-0003: Local summariser as default SummariserPort

## Status

Accepted

## Context

JD summarisation runs on every new lead. Using Claude for every listing couples pipeline correctness to API availability and cost. A small local transformer is sufficient for extractive/abstractive JD summaries.

## Decision

- Define a **SummariserPort** protocol.
- v0.1 default implementation: local transformer adapter (`adapters/summariser_local.py`), toggleable via config.
- Reserve Claude (Anthropic) for complex agents: hunter, drafter, email classifier, researcher.

## Consequences

- Intake can run offline for scrape → gate → store with optional local summary.
- Swapping to a Claude summariser later is an adapter change, not an intake rewrite.
- Local model download / dependency weight is accepted for the summariser path.
