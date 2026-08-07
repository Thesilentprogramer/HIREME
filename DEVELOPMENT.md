# Development

> Local setup, architecture decisions, agent contracts, and contribution notes for Job Intelligence OS.

---

## Phase roadmap (P0–P5)

| Phase | Status | Deliverable |
|-------|--------|-------------|
| **P0** | Done | Exa/Jina fetch layer; `apply_url` on leads; web-board scrapes work |
| **P1** | Done | Resume upload/parse; resume-first onboarding |
| **P2** | Done | `POST /api/agents/match` profile-driven discovery |
| **P3** | Done | LaTeX tailor API + PDF download |
| **P4** | Done | Assisted apply actions in lead detail |
| **P5** | Done | Home / Pipeline / Setup shell + visual refresh |
| **P6a** | Done | Notion DESIGN.md + workspace sidebar shell |
| **P6b** | Done | Semantic match scoring (vector index + NVIDIA embeddings) |
| **P7** | Done | Gmail OAuth, poll, classify, draft emails |
| **P8** | Done | Outreach triple drafts (LinkedIn DM / cold email / recruiter note) ([ADR-0015](docs/adr/0015-triple-draft-outreach.md)) |
| **P9** | Done | Drafter-reviewer tailor + approval gate ([ADR-0010](docs/adr/0010-drafter-reviewer-tailor.md)) |
| **P10** | Done | Scheduled match cron + JobAssist-style LeadCard logos ([ADR-0011](docs/adr/0011-scheduled-match-cron.md)) |
| **P11** | Done | Setup app settings + native LinkedIn/X/Reddit scrape ([ADR-0012](docs/adr/0012-app-settings-native-scrape.md)) |
| **P12a** | Done | HireME branding, logo, scroll landing, sidebar nav ([ADR-0014](docs/adr/0014-hireme-branding-landing.md)) |
| **P12b** | Planned | jobspy boards (Glassdoor, ZipRecruiter, Google Jobs) |
| **Signals** | Done | Tal-style hiring feed; 48h freshness + OpenCLI rate-limit pause ([ADR-0018](docs/adr/0018-signals-feed.md)) |
| **Gmail rules** | Done | PRD taxonomy stage rules + review queue ([ADR-0016](docs/adr/0016-gmail-stage-rules.md)) |
| **Greenhouse** | Done | Careers board watchlists ([ADR-0017](docs/adr/0017-greenhouse-watchlists.md)) |
| **Later** | Planned | LanceDB native tables, outreach swarm, ATS pdftotext loop |

See [ADR-0008](docs/adr/0008-resume-first-exa-fetch.md) and [ADR-0009](docs/adr/0009-gmail-oauth-direct.md).

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Node.js | 20+ | Frontend build, Tauri CLI |
| Python | 3.13+ | FastAPI backend sidecar |
| Rust | stable | Tauri shell compilation |
| uv | latest | Python package management |
| Git | any | Version control |

Optional but recommended:
- Ollama (local model experiments / offline fallback)
- Agent-Reach CLI (`pip install agent-reach`) — install before first run

---

## Quick start

```bash
# Clone the repo
git clone https://github.com/yourusername/job-intelligence-os
cd job-intelligence-os

# Install frontend deps
npm install

# Install Python backend deps
cd backend
uv sync --dev
cd ..

# Copy env and fill in your keys
cp .env.example .env

# Run in dev mode (starts Tauri shell + Python sidecar + Vite)
npm run tauri dev
```

---

## Environment variables

```env
# Required
ANTHROPIC_API_KEY=sk-ant-...
GMAIL_MCP_URL=https://gmailmcp.googleapis.com/mcp/v1

# Scraper config
SCRAPE_INTERVAL_MINUTES=60
SOURCE_PLATFORMS=linkedin,wellfound,naukri,indeed,reddit,twitter

# Job search config
TARGET_ROLES=Software Engineer,Backend Engineer,SDE-2,Senior SWE
TARGET_LOCATIONS=Bangalore,Mumbai,Remote
MAX_SENIORITY_YEARS=8

# Application config
FOLLOW_UP_DAYS=7
BLOCKED_COMPANIES=

# Optional
LINKEDIN_COOKIE=         # needed for LinkedIn scraping via Agent-Reach
TWITTER_COOKIE=          # needed for Twitter via twitter-cli
REDDIT_SESSION=          # needed for Reddit via OpenCLI
```

---

## Project structure

```
job-intelligence-os/
├── src/                        React frontend
│   ├── components/             Shared UI components
│   │   ├── Dashboard.tsx       Main dashboard layout
│   │   ├── KanbanBoard.tsx     5-stage pipeline view
│   │   ├── IntelFeed.tsx       Real-time agent event stream
│   │   ├── AgentPanel.tsx      Agent status + trigger UI
│   │   └── EmailTracker.tsx    Gmail status view
│   ├── hooks/
│   │   ├── useLeads.ts         SQLite lead CRUD via IPC
│   │   ├── useAgents.ts        Agent invocation + status
│   │   └── useWebSocket.ts     Real-time feed connection
│   └── views/
│       ├── Pipeline.tsx
│       ├── Outreach.tsx
│       └── Settings.tsx
│
├── backend/                    Python FastAPI sidecar
│   ├── main.py                 FastAPI app entry, WebSocket endpoint
│   ├── agents/
│   │   ├── scraper.py          Job scraper agent
│   │   ├── hunter.py           Hiring manager finder
│   │   ├── drafter.py          Outreach message drafter
│   │   ├── researcher.py       Company intel agent
│   │   ├── followup.py         Follow-up queue agent
│   │   └── summariser.py       JD summariser (auto-run on save)
│   ├── scrapers/               Agent-Reach source adapters
│   │   ├── linkedin.py
│   │   ├── wellfound.py
│   │   ├── naukri.py
│   │   ├── indeed.py
│   │   ├── reddit.py
│   │   ├── twitter.py
│   │   └── careers.py          Company careers page scraper
│   ├── db/
│   │   ├── sqlite.py           Lead CRM, reminders, outreach drafts
│   │   ├── vectors.py          LanceDB fit scoring
│   │   └── schema.sql          Table definitions
│   ├── email/
│   │   └── watcher.py          Gmail MCP poller + classifier
│   └── quality_gate.py         Lead filtering rules
│
├── src-tauri/                  Tauri Rust shell
│   ├── src/main.rs
│   └── tauri.conf.json
│
├── docs/
│   ├── PRD.md                  Full product requirements
│   ├── DEVELOPMENT.md          This file
│   └── agent-contracts.md      Input/output specs for each agent
│
├── .env.example
├── package.json
├── pyproject.toml
└── README.md
```

---

## Architecture decisions

### Why Tauri over Electron

Tauri apps are smaller (~5MB vs ~100MB) and have a smaller attack surface. Since this tool stores Gmail cookies and Anthropic API keys locally, a lightweight Rust shell is preferable to a full Chromium runtime. Tauri also makes it easier to invoke the Python sidecar as a separate process.

### Why FastAPI as a sidecar, not built-in Rust

All the heavy lifting (Claude API calls, Agent-Reach CLI invocations, SQLite reads) is better written in Python where the ecosystem (LanceDB, Claude SDK, sqlite3, httpx) is mature. FastAPI lets the React frontend talk to the backend via HTTP + WebSockets over a local port. Tauri spawns the sidecar on app start.

### Why Agent-Reach instead of custom scrapers

Agent-Reach maintains a multi-backend routing table per platform (first choice → fallbacks). When LinkedIn blocks a scraping method, Agent-Reach switches to the next option without code changes. Writing and maintaining 8+ scrapers is a full-time job; Agent-Reach is that job, maintained by someone else.

### Why local-first, no cloud sync

This tool handles email content, company research notes, draft outreach messages, and job search strategy — all of which are sensitive. Local SQLite + LanceDB means nothing leaves the machine unless the user explicitly sends it.

### Why Claude API and not a local model

The agents need strong instruction-following, JSON mode, and context handling for long JDs and email threads. Local models at this task quality require hardware most laptops don't have. Claude claude-sonnet-4-6 is fast and cost-effective for the call volume this tool generates (~50–100 calls/day active use).

---

## Agent contracts

Each agent lives in `backend/agents/` and follows this interface:

```python
class AgentResult(TypedDict):
    success: bool
    data: dict
    tokens_used: int
    error: str | None

async def run(input: dict, db: Database) -> AgentResult:
    ...
```

Every run is logged to the `agent_runs` table with input, output, timestamp, and token count.

### Scraper agent input

```json
{
  "platforms": ["linkedin", "wellfound", "naukri"],
  "keywords": ["backend engineer", "SDE-2"],
  "location": "Bangalore",
  "max_results_per_platform": 20
}
```

### Hunter agent input

```json
{
  "company": "Cred",
  "role": "Platform Engineer",
  "lead_id": "uuid"
}
```

### Drafter agent input

```json
{
  "lead_id": "uuid",
  "hiring_manager": {
    "name": "Rohan Mehta",
    "title": "Engineering Manager",
    "profile_url": "https://linkedin.com/in/..."
  },
  "draft_types": ["linkedin_dm", "cold_email", "recruiter_note"]
}
```

### Researcher agent input

```json
{
  "company": "Zepto",
  "lead_id": "uuid"
}
```

### Follow-up agent input

```json
{
  "max_age_days": 7,
  "dry_run": false
}
```

### Summariser agent input

```json
{
  "lead_id": "uuid",
  "jd_raw": "full job description text..."
}
```

---

## Database schema

```sql
CREATE TABLE leads (
  id TEXT PRIMARY KEY,
  company TEXT NOT NULL,
  role TEXT NOT NULL,
  source_platform TEXT,
  source_url TEXT UNIQUE,
  jd_raw TEXT,
  jd_summary TEXT,
  deadline DATE,
  salary_range TEXT,
  location TEXT,
  remote BOOLEAN DEFAULT 0,
  stage TEXT DEFAULT 'saved',
  fit_score REAL,
  quality_score REAL,
  hiring_manager_id TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE companies (
  id TEXT PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  funding_stage TEXT,
  tech_stack TEXT,       -- JSON array
  team_size TEXT,
  recent_news TEXT,      -- JSON array of {headline, url, date}
  glassdoor_score REAL,
  red_flags TEXT,        -- JSON array
  researched_at TIMESTAMP
);

CREATE TABLE hiring_managers (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  name TEXT,
  title TEXT,
  linkedin_url TEXT,
  twitter_url TEXT,
  last_active TEXT,
  found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outreach_drafts (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  draft_type TEXT,       -- linkedin_dm | cold_email | recruiter_note
  content TEXT,
  sent BOOLEAN DEFAULT 0,
  sent_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE reminders (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  type TEXT,             -- follow_up | interview_prep | deadline | custom
  due_at TIMESTAMP,
  message TEXT,
  dismissed BOOLEAN DEFAULT 0
);

CREATE TABLE email_matches (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  gmail_thread_id TEXT,
  classification TEXT,
  stage_updated_to TEXT,
  matched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE agent_runs (
  id TEXT PRIMARY KEY,
  agent_name TEXT,
  input_json TEXT,
  output_json TEXT,
  tokens_used INTEGER,
  success BOOLEAN,
  error TEXT,
  ran_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## Development commands

| Task | Command |
|---|---|
| Desktop dev app | `npm run tauri dev` |
| Frontend only | `npm run dev` |
| TypeScript check | `npm run typecheck` |
| Backend tests | `cd backend && uv run pytest tests/` |
| Rust check | `cd src-tauri && cargo check` |
| Run a single agent | `cd backend && uv run python -m agents.hunter --company="Stripe" --role="SWE"` |
| Check Agent-Reach status | `agent-reach doctor` |
| Reset database | `cd backend && uv run python -m db.reset` |

---

## Adding a new scraper source

1. Create `backend/scrapers/yourplatform.py`
2. Implement the adapter:

```python
from .base import BaseAdapter, NormalizedLead

class YourPlatformAdapter(BaseAdapter):
    platform = "yourplatform"

    async def search(self, keywords: list[str], location: str) -> list[NormalizedLead]:
        # Use Agent-Reach channel or direct Jina/Exa call
        raw = await agent_reach.search(platform="yourplatform", query=keywords)
        return [self.normalise(item) for item in raw]

    def normalise(self, raw: dict) -> NormalizedLead:
        return NormalizedLead(
            company=raw.get("company", ""),
            role=raw.get("title", ""),
            source_url=raw.get("url", ""),
            jd_raw=raw.get("description", ""),
            ...
        )
```

3. Register it in `backend/scrapers/__init__.py`
4. Add to `SOURCE_PLATFORMS` in `.env.example`

---

## Known limitations

- LinkedIn scraping requires a logged-in session cookie (via Agent-Reach's `linkedin-mcp`). Without it, only public job listings via Jina Reader are accessible.
- Naukri rate-limits aggressively — use Exa search as the primary entry point, Jina Reader for full JD fetch.
- Instagram job signals are low quality and mostly noise. Disabled by default.
- **Signals:** OpenCLI searches LinkedIn/X/Reddit sequentially; rate-limits pause a platform for 15 minutes (`signals_state.json`). Feed keeps posts ≤48h old; undated hits capped at 5/platform per refresh. **X and LinkedIn** prefer home timeline (Chrome session via `whoami`) with a hiring-keyword gate; search/jobs backfill only if fewer than 8 timeline hits survive.
- Gmail MCP polling is not a true push notification — there is up to 15 minutes of lag between email arrival and status update.
- LanceDB fit scoring requires embeddings to be generated on first profile setup (~1 minute for a full resume).

---

## Token usage estimates

At typical active job-search usage (scraping 2x/day, 10 new leads/day, 3 outreach drafts/week):

| Agent | Avg tokens/call | Calls/day | Daily total |
|---|---|---|---|
| Summariser | ~800 | 10 | ~8,000 |
| Email watcher | ~200 | 48 | ~9,600 |
| Company researcher | ~1,200 | 3 | ~3,600 |
| Follow-up drafter | ~400 | 2 | ~800 |
| Outreach drafter | ~600 | 1 | ~600 |
| Hunter | ~500 | 2 | ~1,000 |
| **Total** | | | **~23,600/day** |

At claude-sonnet-4-6 pricing this is well under $1/day for active use.

---

*Last updated: July 2026*
