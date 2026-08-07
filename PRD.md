# Job Intelligence OS — Product Requirements Document

> **Status:** In development  
> **Type:** Personal utility tool  
> **Visibility:** Public GitHub (portfolio / craft demonstration)  
> **Not for resume listing** — built to show depth of thinking and personal tooling ability

---

## 1. Problem statement

Job searching is high-stakes and deeply manual. The current workflow looks like this:

- Open 5–6 tabs across LinkedIn, Naukri, Wellfound, Indeed, company career pages
- Copy-paste job descriptions into notes or spreadsheets
- Track application status by memory or colour-coded cells
- Manually check Gmail to figure out if anyone replied
- Write cold DMs from scratch each time
- Forget to follow up
- Have no idea who the actual hiring manager is
- Research companies right before interviews instead of before applying

This is not a workflow problem. It is a signal problem. There is too much noise, too little context, and no memory between sessions.

**Job Intelligence OS** replaces this with a local-first agentic workbench that scrapes, tracks, researches, and drafts — so the human only makes decisions.

---

## 2. Goals

### Primary goals
- Aggregate job listings from 8+ platforms into a single ranked pipeline
- Track application stage automatically via Gmail parsing
- Surface hiring managers and recruiters for target roles
- Draft outreach (LinkedIn DM, cold email, recruiter note) with company context baked in
- Remind for follow-ups at the right time without manual scheduling

### Non-goals
- Silent headless auto-submit (human opens apply URL and confirms)
- ATS bypass or automation that violates platform ToS aggressively
- Multi-user / SaaS product — this is a single-user local tool
- Mobile app

### In scope (resume-first pivot)
- Resume upload + parse → profile-driven job matching
- Per-job LaTeX resume tailoring (compile to PDF when TeX available)
- Assisted apply: open URL, download tailored PDF, mark applied

---

## 3. User

Single user: the person running the tool on their own machine.

**Context:** Active job seeker with 2–5 years of engineering experience, applying to 10–20 roles per week across Indian and global tech companies, comfortable with terminal and dev tools, wants leverage not hand-holding.

---

## 4. Architecture overview

```
┌─────────────────────────────────────────────────────┐
│                   Tauri Desktop Shell               │
│              React + TypeScript frontend            │
└───────────────────┬─────────────────────────────────┘
                    │ IPC
┌───────────────────▼─────────────────────────────────┐
│              FastAPI Python Backend                 │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ Scrapers │  │  Agents  │  │  Email Watcher   │  │
│  └────┬─────┘  └────┬─────┘  └────────┬─────────┘  │
│       │              │                 │             │
│  ┌────▼─────────────▼─────────────────▼──────────┐  │
│  │            SQLite CRM  +  LanceDB Vectors      │  │
│  └────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
                    │
┌───────────────────▼─────────────────────────────────┐
│              Agent-Reach (internet layer)           │
│  LinkedIn · Wellfound · Naukri · Indeed · Reddit   │
│  Twitter/X · Instagram · Company career pages      │
└─────────────────────────────────────────────────────┘
```

**Base:** Forked from [JustHireMe](https://github.com/vasu-devs/JustHireMe)  
**Internet layer:** [Agent-Reach](https://github.com/Panniantong/agent-reach)  
**LLM:** Claude API (claude-sonnet-4-6) via Anthropic SDK  
**Email:** Gmail MCP server  

---

## 5. Core modules

### 5.1 Job scraper

Collects job listings from configured sources, normalises them into a standard lead format, runs them through a quality gate, and stores passing leads in SQLite.

**Sources:**

| Platform | Method | Notes |
|---|---|---|
| LinkedIn | `linkedin-mcp` via Agent-Reach | Profile-based, needs cookie auth |
| Wellfound | Jina Reader + Exa search | Public listings, no auth needed |
| Naukri | Exa search + Jina Reader | Direct scrape blocked; search-first |
| Indeed | Jina Reader | Semi-public |
| Reddit | OpenCLI (r/forhire, r/cscareerquestions, r/india) | Needs Reddit login |
| Twitter/X | `twitter-cli` via Agent-Reach | Job threads, hiring announcements |
| Instagram | OpenCLI | Low signal, optional |
| Company careers | Jina Reader (`r.jina.ai/URL`) | Configured list of target companies |

**Lead schema:**

```json
{
  "id": "uuid",
  "company": "string",
  "role": "string",
  "source_platform": "enum",
  "source_url": "string",
  "jd_raw": "string",
  "jd_summary": "string",
  "deadline": "date | null",
  "salary_range": "string | null",
  "location": "string",
  "remote": "boolean",
  "stage": "enum(saved|applied|screening|interview|offer|rejected|closed)",
  "fit_score": "float",
  "quality_score": "float",
  "hiring_manager_id": "uuid | null",
  "created_at": "timestamp",
  "last_updated": "timestamp"
}
```

**Quality gate filters out:**
- Listings older than 30 days
- Roles requiring 8+ years experience (configurable ceiling)
- Postings with no company name or apply URL
- Duplicate URLs
- Unpaid / equity-only / commission-only roles
- Known spam recruiters (blocklist)

### 5.2 Pipeline kanban

Five-stage kanban board in the dashboard UI:

`Saved → Applied → Screening → Interview → Offer/Closed`

- Cards are draggable between stages
- Stage change triggers a timestamp update and optionally a follow-up reminder
- Deadline badges show urgency (red = ≤2 days, amber = ≤5 days)
- Platform source tag on each card
- Click any card → detail drawer with JD summary, company intel, outreach drafts, email thread

### 5.3 Email tracker

Background polling agent that watches Gmail for job-related emails and auto-updates pipeline stage.

**How it works:**
1. Poll Gmail every 15 minutes via Gmail MCP
2. For each email, check sender domain + subject line against companies in the pipeline
3. Classify email intent with a Claude call: `applied_confirm | recruiter_reach | screening | interview_invite | offer | rejection | generic`
4. Update `stage` field in SQLite accordingly
5. Extract dates from interview invites and create a reminder entry
6. Surface new matches in the intelligence feed

**Stage update rules:**

| Email classified as | Stage updated to |
|---|---|
| `applied_confirm` | Applied |
| `recruiter_reach` | Screening |
| `screening` | Screening |
| `interview_invite` | Interview |
| `offer` | Offer |
| `rejection` | Rejected |

### 5.4 Agent swarm

Six specialised Claude API agents, each callable from the dashboard or triggered automatically.

---

#### Agent 1: Job scraper agent

**Trigger:** Manual ("Scrape now") or scheduled cron  
**Input:** User's configured sources, keywords, location prefs  
**Output:** New leads added to SQLite pipeline  

**System prompt summary:**
> You are a job scraper. Search each configured platform for roles matching the user's profile. Return structured JSON leads. Apply the quality gate rules. Do not return duplicates.

---

#### Agent 2: Hunter agent

**Trigger:** Manual per role, or auto-run on newly applied leads  
**Input:** Company name + role title  
**Output:** List of hiring managers and recruiters with LinkedIn/X URLs  

**How it works:**
- Search LinkedIn for `"[company] [team] hiring manager OR engineering manager`" via `linkedin-mcp`
- Search Twitter/X for `"[company] hiring [role]"` recent threads
- Find people who posted about the role or replied to hiring threads
- Return name, title, profile URL, last active date

**System prompt summary:**
> You are a hiring intelligence agent. Given a company and role, find the most likely hiring manager and any active recruiters using LinkedIn and Twitter. Return structured results. Prioritise people who posted about hiring in the last 30 days.

---

#### Agent 3: Outreach drafter

**Trigger:** Manual from role detail drawer  
**Input:** Role details, company research, hiring manager profile, user's resume summary  
**Output:** Three drafts — LinkedIn DM, cold email, recruiter note  

**Constraints:**
- LinkedIn DM: ≤300 characters, no "I hope this finds you well"
- Cold email: ≤150 words, specific company reference, clear ask
- Recruiter note: ≤100 words, role-specific, no generic opener

**System prompt summary:**
> You are an outreach specialist for senior engineers. Write direct, specific, non-cringe outreach. Reference something real about the company. Never use "I hope this finds you well", "reaching out", or "circling back". The goal is one reply, not a relationship.

---

#### Agent 4: Company researcher

**Trigger:** Manual or auto-run when a lead is saved  
**Input:** Company name  
**Output:** Structured company intel card  

**Fields researched:**
- Funding stage and last round (Crunchbase via Exa)
- Tech stack (engineering blog, job description signals, StackShare)
- Team size estimate
- Recent news (last 90 days)
- Glassdoor sentiment summary (scraped via Jina)
- Known red flags (mass layoffs, founder drama, glassdoor <3.0)

---

#### Agent 5: Follow-up agent

**Trigger:** Scheduled daily, or manual  
**Input:** All applications in `applied` or `screening` stage with no email activity  
**Output:** Draft follow-up messages, queued for review  

**Rules:**
- First follow-up: 7 days after application, if no response
- Second follow-up: 14 days after application
- No third follow-up (avoids spam territory)
- Skip if email tracker detected any incoming email from that company

**System prompt summary:**
> You are writing follow-up messages for job applications. Be brief (≤80 words), reference the specific role, add one sentence of new value. Never say "just checking in". The message should give them a reason to reply, not guilt them into it.

---

#### Agent 6: Role summariser

**Trigger:** Auto-run when a new lead is saved  
**Input:** Raw job description  
**Output:** Structured summary stored in `jd_summary`  

**Output fields:**
- What they actually want (top 3 real requirements)
- Must-have vs nice-to-have breakdown
- Seniority signals (years, scope, ownership language)
- Salary signals (if present)
- Red flags (excessive requirements, vague scope, buzzword soup)
- Culture signals (async, fast-paced, startup vs enterprise)
- Fit score against user profile (0–1 float)

---

### 5.5 Intelligence feed

Real-time feed of agent events surfaced in the dashboard sidebar:

- New hiring manager found
- New job matched your profile (score > 0.7)
- Email status update detected
- Company news alert
- Community signal (someone on Reddit/Twitter discussing your target company)
- Follow-up due

Feed items are clickable and fire the appropriate agent action.

### 5.6 Reminder system

Lightweight reminder table in SQLite:

```sql
CREATE TABLE reminders (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  type TEXT, -- follow_up | interview_prep | deadline | custom
  due_at TIMESTAMP,
  message TEXT,
  dismissed BOOLEAN DEFAULT 0
);
```

Reminders surface in the top bar badge and sidebar. No email/push — in-app only for now.

---

## 6. Data model

### Tables

**leads** — core job pipeline  
**companies** — company intel cache  
**hiring_managers** — found via Hunter agent  
**outreach_drafts** — generated drafts, editable before send  
**reminders** — follow-up and deadline alerts  
**email_matches** — Gmail thread matches per lead  
**agent_runs** — log of every agent invocation (input, output, timestamp, tokens used)  

### Vector store (LanceDB)

**profile_vectors** — embeddings of user's resume, projects, skills  
**lead_vectors** — embeddings of job descriptions  

Used for semantic fit scoring: cosine similarity between profile and JD embeddings generates the `fit_score` field.

---

## 7. Configuration

All config lives in a local `.env` and in-app settings panel. No cloud sync.

| Setting | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Claude API access |
| `GMAIL_MCP_URL` | Gmail MCP server endpoint |
| `SCRAPE_INTERVAL_MINUTES` | How often the scraper runs automatically |
| `FOLLOW_UP_DAYS` | Days before first follow-up (default: 7) |
| `MAX_SENIORITY_YEARS` | Quality gate ceiling for experience requirement |
| `TARGET_ROLES` | List of role titles to search for |
| `TARGET_LOCATIONS` | Location filter |
| `BLOCKED_COMPANIES` | Companies to never surface |
| `SOURCE_PLATFORMS` | Which platforms are active |

---

## 8. Tech stack

| Layer | Technology |
|---|---|
| Desktop shell | Tauri 2 |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS |
| Backend | Python 3.13, FastAPI, WebSockets |
| Database | SQLite (CRM), LanceDB (vectors) |
| Internet layer | Agent-Reach (CLI + MCP routing) |
| LLM | Claude API — `claude-sonnet-4-6` |
| Email | Gmail MCP server |
| Graph (optional) | Kuzu (profile knowledge graph, inherited from JustHireMe) |

---

## 9. What this is not

- Not a product. Not SaaS. Not for other users.
- Not an auto-apply bot. Human reviews every application (assisted apply only).
- Not a generic resume builder UI — uploads existing resume, tailors per job via LaTeX.
- Not cloud-dependent. All data stays local.

---

## 10. Why it's on GitHub

This project exists to demonstrate:

- Agentic system design: orchestrating multiple LLM agents with different specialisations
- Practical MCP integration (Gmail, LinkedIn)
- Local-first architecture with a proper data layer (SQLite + LanceDB + optional Kuzu)
- Real web scraping using Agent-Reach across 8+ platforms
- Tauri desktop app development (Rust shell + React frontend + Python sidecar)
- The gap between "using AI tools" and "building AI tools for yourself"

It is not polished for public users. It is polished enough to show how someone thinks about building software for their own high-stakes problems.

---

## 11. Roadmap

### v0.1 — Core pipeline
- [ ] Fork JustHireMe, clean up base
- [ ] Integrate Agent-Reach as scraping transport
- [ ] Implement 5-stage kanban with SQLite backend
- [ ] Role summariser agent (auto-runs on save)
- [ ] Basic dashboard UI

### v0.2 — Email + follow-up
- [ ] Gmail MCP integration
- [ ] Email classifier agent
- [ ] Auto stage-update from email
- [ ] Follow-up agent with queue UI
- [ ] Reminder system

### v0.3 — Outreach intelligence
- [ ] Hunter agent (LinkedIn + X)
- [ ] Company researcher agent
- [ ] Outreach drafter (DM + email + recruiter note)
- [ ] Intelligence feed (real-time WebSocket)

### v0.4 — Polish
- [ ] Fit scoring with LanceDB
- [ ] Full Stark dashboard UI
- [ ] Agent run logs and token usage tracker
- [ ] Settings panel

---

*Last updated: July 2026*
