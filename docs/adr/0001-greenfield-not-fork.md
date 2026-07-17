# ADR-0001: Greenfield scaffold over JustHireMe fork

## Status

Accepted

## Context

The PRD roadmap suggested forking [JustHireMe](https://github.com/vasu-devs/JustHireMe) as a base. The repo started as docs-only (ARCHITECTURE, PRD, DEVELOPMENT). We need modular seams from day one.

## Decision

Build a greenfield scaffold that follows DEVELOPMENT.md structure. Selectively port patterns from JustHireMe later (kanban UI, optional Kuzu graph) rather than inheriting its module layout wholesale.

## Consequences

- We define our own ports (`PlatformScraper`, `LeadStore`, `SummariserPort`) and deep modules (`LeadIntake`, `QualityGate`).
- No inherited shallow wrappers or foreign naming to untangle.
- Some UI/graph work may need reimplementation instead of reuse.
