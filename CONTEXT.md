# Domain Glossary — Job Intelligence OS

Ubiquitous language for this codebase. Use these terms in code, ADRs, and architecture discussions.

| Term | Meaning |
|---|---|
| **Lead** | A normalised job listing in the application pipeline. Stored in SQLite after intake. |
| **NormalizedLead** | Platform-agnostic shape produced from raw scraper output before quality gating and persistence. |
| **LeadIntake** | Deep pipeline module that accepts raw scraper output and produces stored leads (normalise → dedup → gate → summarise → persist). |
| **Stage** | Kanban position of a lead: `saved` → `applied` → `screening` → `interview` → `offer` / `rejected` / `closed`. |
| **QualityGate** | Deterministic rule module that accepts or rejects a NormalizedLead (age, apply URL, seniority, blocklist, thin JD, unpaid). |
| **Fit score** | Vector similarity between the user's profile and a JD embedding (LanceDB; v0.4). |
| **Intel feed** | Real-time event stream pushed to the dashboard over WebSocket. |
| **Agent** | On-demand LLM task (hunter, drafter, researcher, follow-up, email classifier). Distinct from LeadIntake. |
| **Adapter** | Implementation behind a port — platform scraper, summariser, or store. One adapter = hypothetical seam; two = real. |
| **PlatformScraper** | Port for fetching raw job listings from a source platform. |
| **SourceRouter** | Module that selects and runs enabled PlatformScraper adapters based on config. |
| **LeadStore** | Persistence port for leads (exists-by-URL, insert, list). |
| **SummariserPort** | Port for turning raw JD text into a structured summary. |
| **Sidecar** | Local FastAPI process on `127.0.0.1:8472` owned by the Tauri shell. |
| **Hiring manager** | Person found by the Hunter agent as a likely decision-maker for a role. |
| **Outreach draft** | Generated LinkedIn DM, cold email, or recruiter note awaiting human review. |

---

*Last updated: July 2026*
