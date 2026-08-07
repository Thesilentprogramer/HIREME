CREATE TABLE IF NOT EXISTS leads (
  id TEXT PRIMARY KEY,
  company TEXT NOT NULL,
  role TEXT NOT NULL,
  source_platform TEXT,
  source_url TEXT UNIQUE,
  apply_url TEXT,
  jd_raw TEXT,
  jd_summary TEXT,
  deadline DATE,
  salary_range TEXT,
  location TEXT,
  remote BOOLEAN DEFAULT 0,
  stage TEXT DEFAULT 'saved',
  fit_score REAL,
  quality_score REAL,
  match_score REAL,
  hiring_manager_id TEXT,
  tailored_resume_tex TEXT,
  tailored_resume_pdf TEXT,
  cover_note TEXT,
  tailor_draft_json TEXT,
  applied_at TIMESTAMP,
  application_receipt_json TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS companies (
  id TEXT PRIMARY KEY,
  name TEXT UNIQUE NOT NULL,
  funding_stage TEXT,
  tech_stack TEXT,
  team_size TEXT,
  recent_news TEXT,
  glassdoor_score REAL,
  red_flags TEXT,
  researched_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hiring_managers (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  name TEXT,
  title TEXT,
  linkedin_url TEXT,
  twitter_url TEXT,
  last_active TEXT,
  found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS outreach_drafts (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  draft_type TEXT,
  content TEXT,
  sent BOOLEAN DEFAULT 0,
  sent_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reminders (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  type TEXT,
  due_at TIMESTAMP,
  message TEXT,
  dismissed BOOLEAN DEFAULT 0
);

CREATE TABLE IF NOT EXISTS email_matches (
  id TEXT PRIMARY KEY,
  lead_id TEXT REFERENCES leads(id),
  gmail_thread_id TEXT,
  gmail_message_id TEXT,
  classification TEXT,
  stage_updated_to TEXT,
  subject TEXT,
  snippet TEXT,
  confidence REAL,
  requires_review BOOLEAN DEFAULT 0,
  matched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feed_posts (
  id TEXT PRIMARY KEY,
  source_platform TEXT NOT NULL,
  source_url TEXT NOT NULL UNIQUE,
  author TEXT,
  title TEXT,
  snippet TEXT,
  company_guess TEXT,
  role_guess TEXT,
  posted_at TIMESTAMP,
  fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  dismissed BOOLEAN DEFAULT 0,
  lead_id TEXT REFERENCES leads(id),
  raw_json TEXT
);

CREATE TABLE IF NOT EXISTS agent_runs (
  id TEXT PRIMARY KEY,
  agent_name TEXT,
  input_json TEXT,
  output_json TEXT,
  tokens_used INTEGER,
  success BOOLEAN,
  error TEXT,
  ran_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_leads_stage ON leads(stage);
CREATE INDEX IF NOT EXISTS idx_leads_company ON leads(company);
CREATE INDEX IF NOT EXISTS idx_leads_source_url ON leads(source_url);
CREATE INDEX IF NOT EXISTS idx_email_matches_lead ON email_matches(lead_id);
CREATE INDEX IF NOT EXISTS idx_feed_posts_fetched ON feed_posts(fetched_at DESC);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(due_at) WHERE dismissed = 0;
