# Domain Glossary — Job Intelligence OS

Ubiquitous language for this codebase. Use these terms in code, ADRs, and architecture discussions.

| Term | Meaning |
|---|---|
| **Lead** | A normalised job listing in the application pipeline. Stored in SQLite after intake. |
| **NormalizedLead** | Platform-agnostic shape produced from raw scraper output before quality gating and persistence. |
| **LeadIntake** | Deep pipeline module that accepts raw scraper output and produces stored leads (normalise → dedup → gate → summarise → persist). |
| **ScrapeRun** | Deep module that runs doctor-filtered Agent-Reach search then LeadIntake. |
| **LeadEnrichment** | Deep module that lazily fills company intel + hiring manager on first card open (Agent-Reach fetch → LlmPort → cache). |
| **Stage** | Kanban position of a lead: `saved` → `applied` → `screening` → `interview` → `offer` / `rejected` / `closed`. |
| **QualityGate** | Deterministic rule module that accepts or rejects a NormalizedLead (age, apply URL, seniority, blocklist, thin JD, unpaid). |
| **Fit score** | Vector similarity between the user's profile and a JD embedding (LanceDB; v0.4). |
| **Intel feed** | Real-time event stream pushed to the dashboard over WebSocket. |
| **Agent** | On-demand LLM task (hunter, drafter, researcher, follow-up, email classifier). Distinct from LeadIntake. |
| **Adapter** | Implementation behind a port — Agent-Reach CLI, summariser, or store. One adapter = hypothetical seam; two = real. |
| **AgentReachClient** | Port for the sole internet fetch path (doctor, search, read, install) via CLI subprocess. |
| **Platform config map** | Declarative rows (`id`, channel native/web, domains, query template) driving SourceRouter — not per-platform scraper classes. |
| **SourceRouter** | Module that selects enabled platforms from the config map and calls AgentReachClient. |
| **LeadStore** | Persistence port for leads, companies, and hiring managers. |
| **SummariserPort** | Port for turning raw JD text into a structured summary. Default: Ollama SmolLM (lazy on card open). |
| **LlmPort** | Port for structured JSON completion (`complete_json`). Default: NVIDIA via OpenAI-compatible SDK (enrichment only). |
| **ContextBudget** | Module that caps enrich prompt size (prefer `jd_summary`, clip pages) before LlmPort. |
| **Onboarding** | First-run wizard: Agent-Reach install → doctor → optional LinkedIn/X/Reddit auth (skippable). |
| **Sidecar** | Local FastAPI process on `127.0.0.1:8472` owned by the Tauri shell. |
| **Hiring manager** | Person found during LeadEnrichment as a likely decision-maker for a role. |
| **Outreach draft** | Generated LinkedIn DM, cold email, or recruiter note awaiting human review. |

---

*Last updated: July 2026*
