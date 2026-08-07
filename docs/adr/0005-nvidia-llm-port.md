# ADR-0005: NVIDIA default via OpenAI-compatible LlmPort

## Status

Accepted

## Context

Enrichment and future agents need structured JSON from an LLM. The product must support multiple vendors (Claude, Gemini, OpenAI, Groq, NVIDIA) without coupling pipeline code to one SDK.

## Decision

- Define `LlmPort.complete_json(system, user) -> dict`.
- Default provider: **NVIDIA NIM** using the **OpenAI Python SDK** with `base_url=https://integrate.api.nvidia.com/v1` and `NVIDIA_API_KEY`.
- Other providers plug in by changing provider/base_url/key (same adapter class when OpenAI-compatible).

## Consequences

- Enrichment and agents never import vendor SDKs directly.
- Local `SummariserPort` remains separate for cheap JD text.
- Missing API key returns empty JSON (logged), so scrape still works.
