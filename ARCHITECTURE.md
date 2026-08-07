# Architecture

> Deep technical reference for Job Intelligence OS — system topology, data flow, scraper pipeline internals, dashboard rendering, retrieval design, and the personal notification bot layer.

---

## Table of contents

1. [System topology](#1-system-topology)
2. [Scraper pipeline](#2-scraper-pipeline)
3. [Retrieval layer](#3-retrieval-layer)
4. [Dashboard data flow](#4-dashboard-data-flow)
5. [Agent execution model](#5-agent-execution-model)
6. [Notification bot](#6-notification-bot)
7. [Data stores](#7-data-stores)
8. [Security model](#8-security-model)
9. [Failure handling](#9-failure-handling)

---

## 1. System topology

```
╔══════════════════════════════════════════════════════════════════╗
║                      YOUR MACHINE (local)                       ║
║                                                                  ║
║  ┌──────────────────────────────────────────────────────────┐   ║
║  │                   Tauri Desktop Shell                    │   ║
║  │                                                          │   ║
║  │   ┌────────────────────────────────────────────────┐    │   ║
║  │   │          React + TypeScript UI                 │    │   ║
║  │   │   Dashboard · Pipeline · Outreach · Settings   │    │   ║
║  │   └─────────────────┬──────────────────────────────┘    │   ║
║  │                     │ Tauri IPC bridge                   │   ║
║  └─────────────────────┼──────────────────────────────────--┘   ║
║                        │                                         ║
║  ┌─────────────────────▼──────────────────────────────────┐     ║
║  │              FastAPI Python Sidecar                    │     ║
║  │                   localhost:8472                       │     ║
║  │                                                        │     ║
║  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────┐  │     ║
║  │  │ Scrapers │ │  Agents  │ │  Email   │ │  Notif  │  │     ║
║  │  │  Layer   │ │  Layer   │ │ Watcher  │ │  Bot    │  │     ║
║  │  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬────┘  │     ║
║  │       └────────────┴────────────┴─────────────┘       │     ║
║  │                          │                             │     ║
║  │  ┌───────────────────────▼──────────────────────────┐  │     ║
║  │  │           Local Data Layer                       │  │     ║
║  │  │   SQLite (CRM)  ·  LanceDB (vectors)             │  │     ║
║  │  └──────────────────────────────────────────────────┘  │     ║
║  └────────────────────────────────────────────────────────┘     ║
║                                                                  ║
╚═══════╤══════════════════╤═══════════════════╤══════════════════╝
        │                  │                   │
        ▼                  ▼                   ▼
 ┌─────────────┐   ┌──────────────┐   ┌──────────────┐
 │ Agent-Reach │   │  Claude API  │   │  Gmail MCP   │
 │  (scraping) │   │  (Anthropic) │   │   (email)    │
 └──────┬──────┘   └──────────────┘   └──────────────┘
        │
        ▼
 ┌──────────────────────────────────────────────┐
 │           Platform Internet Layer            │
 │  LinkedIn · Wellfound · Naukri · Indeed      │
 │  Reddit · Twitter/X · Instagram · Careers   │
 └──────────────────────────────────────────────┘

        +
        ▼
 ┌──────────────────────────────────────────────┐
 │         Personal Notification Layer          │
 │   Telegram Bot  ·  Discord Bot  ·  WhatsApp  │
 │        (your choice — one is enough)         │
 └──────────────────────────────────────────────┘
```

**Process model:**
- Tauri shell starts → spawns Python sidecar on port 8472
- Frontend talks to sidecar via HTTP REST + WebSocket
- Sidecar owns all DB access, agent calls, scraper runs, and bot delivery
- Nothing talks to the internet except through the sidecar

---

## 2. Scraper pipeline

### 2.1 Full flow

```
Trigger (cron / manual)
        │
        ▼
┌───────────────────┐
│   Source Router   │  ← reads SOURCE_PLATFORMS from config
│                   │
│ LinkedIn          │──► Agent-Reach native (linkedin-mcp / Jina)
│ X (Twitter)       │──► Agent-Reach native (twitter-cli)
│ Reddit            │──► Agent-Reach native (OpenCLI / rdt-cli)
│ Wellfound         │──► Agent-Reach web/Exa (wellfound.com, angel.co)
│ Workatastartup    │──► Agent-Reach web (workatstartup.com)
│ Indeed            │──► Agent-Reach web (indeed.com)
│ Instahyre         │──► Agent-Reach web (instahyre.com)
│ Job24x            │──► Agent-Reach web (job24x.com)
│ Jobfound          │──► Agent-Reach web (jobfound.com)
└────────┬──────────┘
         │ raw results (unstructured per platform)
         ▼
┌───────────────────┐
│   Normaliser      │  ← converts each platform's schema
│                   │     to standard NormalizedLead dict
│  company          │
│  role             │
│  source_url       │
│  jd_raw           │
│  posted_date      │
│  location         │
│  salary_raw       │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  Deduplicator     │  ← checks source_url against SQLite
│                   │     discards already-seen URLs
└────────┬──────────┘
         │ new leads only
         ▼
┌───────────────────┐
│  Quality Gate     │  ← deterministic rule checks
│                   │
│  ✗ age > 30d      │
│  ✗ no apply URL   │
│  ✗ exp > ceiling  │
│  ✗ unpaid/equity  │
│  ✗ blocklist co.  │
│  ✗ thin JD < 80w  │
└────────┬──────────┘
         │ passing leads
         ▼
┌───────────────────┐
│  Summariser Agent │  ← Claude call per lead
│                   │     extracts structured summary
│  what they want   │     fit signals, red flags,
│  must-have skills │     seniority, salary parse
│  red flags        │
│  fit_score (0–1)  │
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│   SQLite Writer   │  ← inserts to leads table
│  + LanceDB embed  │     generates JD embedding
│                   │     computes cosine sim vs profile
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  Intelligence     │  ← pushes event to WebSocket feed
│  Feed Publisher   │     "3 new leads found · top: Zepto"
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  Bot Dispatcher   │  ← sends digest to Telegram/Discord
│                   │     if fit_score > threshold (0.7)
│  "2 strong leads" │
│  Zepto · Stripe   │
└───────────────────┘
```

### 2.2 Agent-Reach channel routing

Each platform has a primary and one or more fallback backends. Agent-Reach handles the routing:

```
LinkedIn jobs
  Primary  → linkedin-mcp (MCP server, browser login state)
  Fallback → Jina Reader on public listing URLs

Wellfound
  Primary  → Exa semantic search ("software engineer bangalore wellfound")
             → Jina Reader fetch of each result URL
  Fallback → Direct Jina Reader on wellfound.com/jobs

Naukri
  Primary  → Exa search ("naukri.com backend engineer bangalore")
             → Jina Reader fetch
  Fallback → None (direct scrape blocks reliably)

Indeed
  Primary  → Jina Reader (indeed.com/jobs?q=...)
  Fallback → Exa search

Reddit
  Primary  → OpenCLI (logged-in Chrome session)
             subreddits: r/forhire r/cscareerquestions r/india r/developersIndia
  Fallback → rdt-cli with cookie

Twitter/X
  Primary  → twitter-cli
             queries: "hiring engineer bangalore" "SDE-2 opening" "[company] hiring"
  Fallback → OpenCLI (Chrome session)

Company careers pages
  Primary  → Jina Reader on each configured URL
  No fallback (if the page is down, skip)
```

### 2.3 Normalised lead schema

Every scraper adapter must return this shape. Missing fields are null, never omitted:

```python
@dataclass
class NormalizedLead:
    company: str
    role: str
    source_platform: str       # linkedin | wellfound | naukri | indeed | reddit | twitter | careers
    source_url: str            # must be unique — used for dedup
    jd_raw: str
    posted_date: date | None
    location: str | None
    remote: bool
    salary_raw: str | None     # unparsed string e.g. "₹20–35 LPA"
    apply_url: str | None
    scraped_at: datetime
```

---

## 3. Retrieval layer

The retrieval layer answers two questions for every agent call:

1. **Is this lead relevant to me?** (fit scoring via LanceDB)
2. **What do I know about this company / role / person?** (context assembly from SQLite + cache)

### 3.1 Fit scoring with LanceDB

```
Profile setup (one-time)
  Resume text + projects + skills
         │
         ▼ embed (claude or sentence-transformers)
  profile_vectors table in LanceDB
         │
         ▼
  stored as float32[1536] vectors


Per new lead
  jd_raw text
         │
         ▼ embed (same model)
  lead_vectors table in LanceDB
         │
         ▼ cosine similarity vs profile_vectors
  fit_score: 0.0 → 1.0
         │
         ├─ > 0.75 → "Strong fit" · bot notification · top of kanban
         ├─ 0.5–0.75 → "Decent fit" · added to pipeline
         └─ < 0.5 → "Weak fit" · saved but greyed out


Retrieval at agent call time
  "Find 5 most relevant past leads similar to Zepto SDE-2"
         │
         ▼ embed query
         ▼ ANN search in LanceDB
         ▼ return top-k with scores
```

### 3.2 Context assembly for agents

Before any Claude call, the sidecar assembles a context bundle:

```python
def assemble_context(lead_id: str) -> dict:
    lead = db.get_lead(lead_id)
    company = db.get_company(lead.company)
    manager = db.get_hiring_manager(lead.hiring_manager_id)
    past_drafts = db.get_drafts(lead_id)
    similar_leads = lancedb.search(lead.jd_raw, top_k=3)
    email_thread = db.get_email_matches(lead_id)

    return {
        "lead": lead,
        "company_intel": company,
        "hiring_manager": manager,
        "past_outreach": past_drafts,
        "similar_applications": similar_leads,
        "email_context": email_thread,
    }
```

This context bundle is injected into the agent system prompt. Agents never call the DB themselves — they receive pre-assembled context and return structured JSON.

### 3.3 Email retrieval and classification

```
Gmail MCP poll (every 15 min)
        │
        ▼
fetch emails from last N minutes
        │
        ▼
for each email:
  extract sender_domain, subject, snippet
        │
        ▼
  fuzzy match sender_domain against
  companies table (e.g. "stripe.com" → "Stripe")
        │
  match found?
  ├─ YES → classify email intent via Claude
  │          prompt: "Given subject + snippet, classify:
  │                   applied_confirm | recruiter_reach |
  │                   screening | interview_invite |
  │                   offer | rejection | generic"
  │        → update lead stage
  │        → extract dates (interview_invite)
  │        → create reminder if interview
  │        → push to intel feed
  │        → notify bot
  └─ NO  → discard
```

---

## 4. Dashboard data flow

### 4.1 Startup sequence

```
Tauri shell starts
       │
       ▼
spawn Python sidecar (localhost:8472)
       │
       ▼
React app loads → calls GET /api/bootstrap
       │
       ▼
Bootstrap response:
  {
    leads: Lead[],          ← all pipeline leads, grouped by stage
    reminders: Reminder[],  ← due within 48h
    agent_statuses: {},     ← which agents are running/idle
    intel_feed: Event[],    ← last 20 feed events
    metrics: {
      applied_this_week: int,
      in_interview: int,
      awaiting_response: int,
      outreach_sent: int,
      response_rate: float
    }
  }
       │
       ▼
React renders dashboard from bootstrap payload
       │
       ▼
React opens WebSocket → ws://localhost:8472/ws
(receives live intel feed events from here on)
```

### 4.2 WebSocket event types

The sidecar pushes events over WebSocket in real time. Frontend subscribes and updates local state:

```typescript
type FeedEvent =
  | { type: "new_lead";       lead: Lead; fit_score: number }
  | { type: "stage_updated";  lead_id: string; from: Stage; to: Stage; source: "email" | "manual" }
  | { type: "agent_started";  agent: AgentName }
  | { type: "agent_done";     agent: AgentName; summary: string }
  | { type: "manager_found";  lead_id: string; manager: HiringManager }
  | { type: "email_matched";  lead_id: string; classification: EmailClass }
  | { type: "reminder_due";   reminder: Reminder }
  | { type: "company_intel";  company: string; summary: string }
  | { type: "bot_sent";       channel: "telegram" | "discord" | "whatsapp"; message: string }
```

### 4.3 Kanban state management

Kanban columns are derived from the `stage` field in SQLite. Stage changes (drag-drop or agent-triggered) follow this flow:

```
User drags card  →  React optimistic update
                 →  PATCH /api/leads/{id}/stage { stage: "screening" }
                 →  SQLite update
                 →  WebSocket broadcast stage_updated event
                 →  All connected clients update (in case of multi-window)
                 →  Check if reminder needed (e.g. moved to interview → create prep reminder)
```

### 4.4 API surface (FastAPI)

```
GET  /api/bootstrap                     → full initial state
GET  /api/leads                         → paginated lead list
GET  /api/leads/{id}                    → single lead with full context
PATCH /api/leads/{id}/stage             → update kanban stage
GET  /api/leads/{id}/context            → assembled context bundle for agents

POST /api/agents/scrape                 → trigger scraper run
POST /api/agents/hunt    {lead_id}      → find hiring manager
POST /api/agents/draft   {lead_id}      → generate outreach drafts
POST /api/agents/research {lead_id}     → company intel
POST /api/agents/summarise {lead_id}    → JD summariser
POST /api/agents/followup               → run follow-up queue

GET  /api/reminders                     → active reminders
POST /api/reminders/{id}/dismiss

GET  /api/feed                          → last 50 intel feed events

GET  /api/bot/status                    → bot connection status
POST /api/bot/test                      → send test message to yourself

WS   /ws                                → real-time event stream
```

---

## 5. Agent execution model

Agents are not background threads. They run on-demand (HTTP POST) or on schedule (APScheduler). Each agent is a pure async function:

```python
async def run_agent(name: str, input: dict, db: Database) -> AgentResult:
    ctx = assemble_context(input.get("lead_id"))
    prompt = build_prompt(name, input, ctx)

    response = await anthropic.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=AGENT_SYSTEM_PROMPTS[name],
        messages=[{"role": "user", "content": prompt}]
    )

    result = parse_agent_output(name, response)
    log_agent_run(name, input, result, response.usage)
    publish_feed_event(result)
    return result
```

### Scheduled agents (APScheduler)

```python
scheduler.add_job(scraper_agent.run,    "interval", minutes=60)
scheduler.add_job(email_watcher.run,    "interval", minutes=15)
scheduler.add_job(followup_agent.run,   "cron",     hour=9, minute=0)
scheduler.add_job(reminder_checker.run, "interval", minutes=30)
```

All scheduled jobs are disabled when the Tauri window is closed (sidecar shuts down with it).

---

## 6. Notification bot

This is the layer that closes the loop when you're not looking at the dashboard. One of three options — pick what you already use daily. **Telegram is the recommended default** — easiest to self-host, best Python library, no webhook complications for personal use.

### 6.1 What the bot sends you

The bot is read-only delivery. It does not take commands (no chat interface, no slash commands). It sends you structured digests and alerts. You act on them in the dashboard.

**Message types:**

```
[NEW LEADS] 3 strong matches found
━━━━━━━━━━━━━━━━━━━━━
🟢 Zepto · Senior Backend Engineer (fit: 87%)
   Bangalore · ₹30–45 LPA · Posted 2h ago
   → Kafka, Go, distributed systems

🟢 Stripe · Software Engineer (fit: 82%)
   Remote India eligible · Posted 4h ago
   → Payments infra, Python, system design

🟡 Groww · ML Engineer (fit: 71%)
   Bangalore · Posted 1d ago
   → MLOps, Python, Kubernetes
━━━━━━━━━━━━━━━━━━━━━
Open dashboard to act ↗


[EMAIL ALERT] Cred replied
━━━━━━━━━━━━━━━━━━━━━
Stage updated: Applied → Interview
Subject: "Technical Round — Platform Engineer"
📅 Interview: Thursday 3:00 PM
Reminder set. Check dashboard for prep notes.


[FOLLOW-UP DUE] 3 applications need a nudge
━━━━━━━━━━━━━━━━━━━━━
• Stripe SWE — 7 days, no response
• PhonePe Backend — 9 days, no response
• Dunzo SDE-2 — 12 days, no response
Draft follow-ups queued in dashboard.


[WEEKLY DIGEST] Sunday 9:00 AM
━━━━━━━━━━━━━━━━━━━━━
Applied: 11  |  Responses: 4  |  Rate: 36%
Interviews: 2  |  Offers: 1
Scraped: 87 leads  |  Passed gate: 23
Strong fits: 8  |  Outreach sent: 6
```

---

### 6.2 Telegram (recommended)

**Setup:**

1. Message `@BotFather` on Telegram → `/newbot` → get your `BOT_TOKEN`
2. Start a chat with your new bot → send any message
3. Get your `CHAT_ID`:
   ```bash
   curl https://api.telegram.org/bot<BOT_TOKEN>/getUpdates
   # look for "chat": {"id": 123456789}
   ```
4. Add to `.env`:
   ```env
   NOTIFICATION_CHANNEL=telegram
   TELEGRAM_BOT_TOKEN=123456789:ABC-...
   TELEGRAM_CHAT_ID=123456789
   ```

**Implementation (`backend/notif/telegram.py`):**

```python
import httpx
from .base import NotifChannel, Message

class TelegramChannel(NotifChannel):
    BASE = "https://api.telegram.org/bot{token}"

    def __init__(self, token: str, chat_id: str):
        self.token = token
        self.chat_id = chat_id
        self.base_url = self.BASE.format(token=token)

    async def send(self, msg: Message) -> bool:
        text = self._format(msg)
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/sendMessage",
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                }
            )
        return resp.status_code == 200

    def _format(self, msg: Message) -> str:
        header = f"<b>[{msg.type.upper()}]</b> {msg.title}\n"
        divider = "━" * 21 + "\n"
        body = "\n".join(msg.lines)
        return header + divider + body
```

**No server needed.** Telegram's long-polling API works fine for personal use. The sidecar calls the send endpoint directly — no webhook, no ngrok, no public URL.

---

### 6.3 Discord

**Setup:**

1. Create a private Discord server (or use an existing one)
2. Create a channel e.g. `#job-alerts`
3. Channel Settings → Integrations → Webhooks → New Webhook → copy URL
4. Add to `.env`:
   ```env
   NOTIFICATION_CHANNEL=discord
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/.../.../
   ```

**Implementation (`backend/notif/discord.py`):**

```python
import httpx
from .base import NotifChannel, Message

class DiscordChannel(NotifChannel):

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send(self, msg: Message) -> bool:
        payload = {
            "embeds": [{
                "title": f"[{msg.type.upper()}] {msg.title}",
                "description": "\n".join(msg.lines),
                "color": self._color(msg.type),
            }]
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(self.webhook_url, json=payload)
        return resp.status_code in (200, 204)

    def _color(self, msg_type: str) -> int:
        return {
            "new_leads":   0x22C55E,   # green
            "email_alert": 0x3B82F6,   # blue
            "followup":    0xF59E0B,   # amber
            "digest":      0x8B5CF6,   # purple
        }.get(msg_type, 0x6B7280)
```

**Discord webhooks have a rate limit of 30 messages/minute.** Not a concern for personal use — you'll never come close. No bot token needed, no server invite. The webhook URL is the only credential.

---

### 6.4 WhatsApp

WhatsApp does not have a free personal bot API. Two viable options:

**Option A: Twilio WhatsApp sandbox (easiest)**

1. Sign up at twilio.com → enable WhatsApp sandbox (free tier, good enough for personal)
2. Send the join code from your WhatsApp to the Twilio number
3. Add to `.env`:
   ```env
   NOTIFICATION_CHANNEL=whatsapp
   TWILIO_ACCOUNT_SID=AC...
   TWILIO_AUTH_TOKEN=...
   TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
   TWILIO_WHATSAPP_TO=whatsapp:+91XXXXXXXXXX
   ```

```python
# backend/notif/whatsapp.py
from twilio.rest import Client
from .base import NotifChannel, Message

class WhatsAppChannel(NotifChannel):
    def __init__(self, sid, token, from_, to):
        self.client = Client(sid, token)
        self.from_ = from_
        self.to = to

    def send(self, msg: Message) -> bool:
        body = f"[{msg.type.upper()}] {msg.title}\n\n" + "\n".join(msg.lines)
        m = self.client.messages.create(body=body, from_=self.from_, to=self.to)
        return m.status not in ("failed", "undelivered")
```

**Tradeoff:** Twilio sandbox has a 24-hour session window — you need to re-join the sandbox every day unless you move to a paid Twilio number (~$1/month). Fine for testing, annoying long-term.

**Option B: whatsapp-web.js (unofficial, no cost)**

Runs a headless Chrome with your WhatsApp Web session. More setup, no cost, no limits:

```bash
npm install whatsapp-web.js qrcode-terminal
```

```javascript
// notif/whatsapp_bridge.js — runs as a separate Node process
const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const express = require('express');

const app = express();
app.use(express.json());

const client = new Client({ authStrategy: new LocalAuth() });

client.on('qr', qr => qrcode.generate(qr, { small: true }));
client.on('ready', () => console.log('WhatsApp bridge ready'));
client.initialize();

app.post('/send', async (req, res) => {
    const { to, message } = req.body;
    await client.sendMessage(`${to}@c.us`, message);
    res.json({ ok: true });
});

app.listen(8473);
```

Python sidecar POSTs to `localhost:8473/send`. QR scan once, session persists. **This is unofficial and violates WhatsApp ToS — use at own risk, personal use only.**

**Recommendation: use Telegram.** It has the cleanest personal bot API, no ToS concerns, great Python library, and zero maintenance.

---

### 6.5 Notification router (`backend/notif/router.py`)

Single interface — swap channels by changing `NOTIFICATION_CHANNEL` in `.env`:

```python
from .telegram import TelegramChannel
from .discord import DiscordChannel
from .whatsapp import WhatsAppChannel
from .base import NotifChannel, Message
import os

def get_channel() -> NotifChannel | None:
    ch = os.getenv("NOTIFICATION_CHANNEL", "none")
    if ch == "telegram":
        return TelegramChannel(
            token=os.getenv("TELEGRAM_BOT_TOKEN"),
            chat_id=os.getenv("TELEGRAM_CHAT_ID")
        )
    if ch == "discord":
        return DiscordChannel(
            webhook_url=os.getenv("DISCORD_WEBHOOK_URL")
        )
    if ch == "whatsapp":
        return WhatsAppChannel(
            sid=os.getenv("TWILIO_ACCOUNT_SID"),
            token=os.getenv("TWILIO_AUTH_TOKEN"),
            from_=os.getenv("TWILIO_WHATSAPP_FROM"),
            to=os.getenv("TWILIO_WHATSAPP_TO")
        )
    return None  # notifications disabled

channel = get_channel()

async def notify(msg: Message) -> None:
    if channel:
        await channel.send(msg)
```

### 6.6 When notifications fire

| Trigger | Sends to bot |
|---|---|
| New lead with fit_score > 0.75 | Immediately after scrape |
| Email classified as interview_invite or offer | Immediately |
| Email classified as rejection | Immediately |
| Follow-up queue has items | Daily at 9:00 AM |
| Reminders due in next 2 hours | When reminder_checker runs |
| Weekly digest | Sunday 9:00 AM |
| Agent error / scrape failure | Immediately |

All notification sends are fire-and-forget. Failures are logged to `agent_runs` but do not block pipeline operations.

---

## 7. Data stores

### SQLite

Used for all structured application data. Single file at `~/.job-intelligence-os/db.sqlite`. Accessed via `aiosqlite` (async).

Indexes to add on first run:
```sql
CREATE INDEX idx_leads_stage ON leads(stage);
CREATE INDEX idx_leads_company ON leads(company);
CREATE INDEX idx_leads_source_url ON leads(source_url);
CREATE INDEX idx_email_matches_lead ON email_matches(lead_id);
CREATE INDEX idx_reminders_due ON reminders(due_at) WHERE dismissed = 0;
```

### LanceDB

Used for vector similarity search only. Two tables:

```
~/.job-intelligence-os/lancedb/
  profile_vectors/    ← your resume + projects embeddings
  lead_vectors/       ← JD embeddings, one per lead
```

Embedding model: `text-embedding-3-small` via OpenAI API (cheapest, good enough) or `all-MiniLM-L6-v2` via sentence-transformers (fully local, no API cost).

Set in `.env`:
```env
EMBEDDING_PROVIDER=openai   # or local
OPENAI_API_KEY=sk-...       # only if openai
```

### File cache

Company research and JD summaries are cached as JSON files to avoid re-fetching:

```
~/.job-intelligence-os/cache/
  companies/stripe.json
  companies/cred.json
  jd_summaries/abc123.json
```

Cache TTL: 7 days for company intel, permanent for JD summaries.

---

## 8. Security model

| Asset | Storage | Access |
|---|---|---|
| Anthropic API key | `.env` file, `chmod 600` | Sidecar process only |
| Gmail MCP credentials | OS credential store (keychain) | MCP client in sidecar |
| LinkedIn cookie | `~/.agent-reach/config.yaml`, `chmod 600` | Agent-Reach CLI |
| Telegram bot token | `.env` file | Sidecar process only |
| Discord webhook URL | `.env` file | Sidecar process only |
| SQLite database | `~/.job-intelligence-os/db.sqlite` | Sidecar only, no remote access |

**Nothing is transmitted to external servers except:**
- Claude API calls (job descriptions, agent prompts) → Anthropic
- Gmail MCP reads → Google (via MCP server)
- Platform scraping requests → target platforms via Agent-Reach
- Bot notifications → Telegram/Discord/Twilio

**The Tauri IPC bridge is local-only.** The FastAPI sidecar binds to `127.0.0.1:8472`, not `0.0.0.0`. No external network access to the sidecar.

---

## 9. Failure handling

### Scraper failures

```python
for platform in enabled_platforms:
    try:
        leads = await scrapers[platform].search(...)
        new_leads.extend(leads)
    except ScraperError as e:
        log.warning(f"{platform} scrape failed: {e}")
        await notify(Message(type="agent_error", title=f"{platform} scraper failed", lines=[str(e)]))
        continue   # never crash the whole run on one platform failure
```

### Claude API failures

All agent calls have a retry with exponential backoff (3 attempts, 2s/4s/8s delay). On final failure, the lead is left in `pending_summary` state and retried on next scheduler tick.

### Gmail polling failures

If Gmail MCP returns an error (network, auth expiry), the watcher logs the failure and skips that poll cycle. It does not mark emails as read unless classification succeeded.

### Bot delivery failures

Non-blocking. Logged to `agent_runs`. A failed Telegram send does not affect the scrape, the pipeline, or any other operation.

### Sidecar crash recovery

Tauri monitors the sidecar process and restarts it automatically. SQLite writes are transactional — no partial writes. LanceDB is append-only during normal operation. On restart, the sidecar picks up where it left off via APScheduler's job store.

---

*Last updated: July 2026*
