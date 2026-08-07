export type Stage =
  | "saved"
  | "applied"
  | "screening"
  | "interview"
  | "offer"
  | "rejected"
  | "closed";

export type Lead = {
  id: string;
  company: string;
  role: string;
  source_platform: string;
  source_url: string;
  apply_url: string | null;
  jd_raw: string;
  jd_summary: string | null;
  deadline: string | null;
  salary_range: string | null;
  location: string | null;
  remote: boolean;
  stage: Stage | string;
  fit_score: number | null;
  quality_score: number | null;
  match_score: number | null;
  hiring_manager_id: string | null;
  tailored_resume_tex: string | null;
  tailored_resume_pdf: string | null;
  cover_note: string | null;
  applied_at: string | null;
  application_receipt: ApplicationReceipt | null;
  tailor_draft: TailorDraft | null;
  created_at: string | null;
  last_updated: string | null;
};

export type TailorReview = {
  strengths: string[];
  gaps: string[];
  suggestions: string[];
};

export type TailorDraft = {
  summary: string;
  skills: string[];
  experience: string[];
  cover_note: string;
  review?: TailorReview;
};

export type ApplicationReceipt = {
  confirmed_at: string;
  apply_url: string;
  tailored_resume_pdf: string | null;
  cover_note: string | null;
  match_score: number | null;
  user_notes: string;
};

export type UserProfile = {
  name: string;
  email: string;
  phone: string;
  summary: string;
  skills: string[];
  roles: string[];
  keywords: string[];
  locations: string[];
  years_experience: number | null;
  education: string[];
  experience_bullets: string[];
  resume_filename: string | null;
  resume_text: string;
  parsed_at: string | null;
};

export type Company = {
  id: string;
  name: string;
  funding_stage: string | null;
  tech_stack: string[];
  team_size: string | null;
  recent_news: { headline?: string; url?: string }[];
  glassdoor_score: number | null;
  red_flags: string[];
  researched_at: string | null;
};

export type HiringManager = {
  id: string;
  lead_id: string;
  name: string;
  title: string | null;
  linkedin_url: string | null;
  twitter_url: string | null;
  last_active: string | null;
  found_at: string | null;
};

export type OnboardingState = {
  completed: boolean;
  skipped_auth: string[];
  platforms_ready: string[];
  last_doctor: {
    installed?: boolean;
    channels?: { name: string; healthy: boolean; detail: string }[];
  };
};

export type BootstrapResponse = {
  leads: Lead[];
  reminders: unknown[];
  agent_statuses: Record<string, unknown>;
  intel_feed: unknown[];
  onboarding: OnboardingState;
  profile: UserProfile;
  scheduler?: SchedulerSettings;
  metrics: {
    needs_you_count: number;
    applied_this_week: number;
    in_interview: number;
    awaiting_response: number;
    outreach_sent: number;
    response_rate: number;
  };
};

export type SchedulerSettings = {
  match_enabled: boolean;
  match_interval_hours: number;
  last_match_run_at: string | null;
  last_match_result: {
    accepted?: number;
    rejected?: number;
    duplicates?: number;
    error?: string | null;
  };
  next_match_run_at?: string | null;
  email_poll_enabled?: boolean;
  email_poll_interval_minutes?: number;
  last_email_poll_at?: string | null;
  last_email_poll_result?: Record<string, unknown>;
  next_email_poll_at?: string | null;
  boards_enabled?: boolean;
  boards_interval_hours?: number;
  last_boards_run_at?: string | null;
  last_boards_result?: Record<string, unknown>;
  next_boards_run_at?: string | null;
};

export type AppSettings = {
  exa_api_key: string;
  exa_api_key_configured?: boolean;
  jina_api_key: string;
  jina_api_key_configured?: boolean;
  nvidia_api_key: string;
  nvidia_api_key_configured?: boolean;
  openai_api_key: string;
  openai_api_key_configured?: boolean;
  llm_provider: string;
  llm_model: string;
  llm_base_url: string;
  blocked_companies: string;
  summariser_enabled: boolean | null;
  summariser_provider: string;
  summariser_model: string;
  summariser_base_url: string;
  allow_keychain_platforms: boolean | null;
  web_platforms: Record<string, boolean>;
  linkedin_enabled: boolean;
  twitter_enabled: boolean;
  reddit_enabled: boolean;
  careers_boards?: CareersBoard[];
  enabled_platforms?: string[];
  web_platform_ids?: string[];
};

export type CareersBoard = {
  vendor: string;
  token: string;
  label: string;
};

export type DoctorChannel = {
  name: string;
  healthy: boolean;
  detail: string;
};

export type IntakeLeadResponse = {
  ok: boolean;
  duplicate?: boolean;
  lead: Lead | null;
  error?: string;
  allow_manual?: boolean;
};

export type ScrapeResponse = {
  accepted: number;
  rejected: number;
  duplicates: number;
  leads: Lead[];
  rejection_reasons: { company: string; role: string; reason: string }[];
  error?: string;
};

export type MatchResponse = ScrapeResponse & {
  profile_keywords?: string[];
  location?: string;
};

export type LeadDetailResponse = {
  lead: Lead;
  company: Company | null;
  hiring_manager: HiringManager | null;
  email_matches?: EmailMatch[];
  email_draft?: EmailDraft;
  outreach_drafts?: OutreachDraft[];
};

export type EnrichResponse = {
  ok: boolean;
  cached: boolean;
  lead: Lead;
  company: Company | null;
  hiring_manager: HiringManager | null;
};

export type TailorResponse = {
  ok: boolean;
  lead: Lead;
  draft: TailorDraft;
  pending: boolean;
  compiled?: boolean;
  pdf_url?: string | null;
};

export type AppView = "home" | "pipeline" | "outreach" | "signals" | "email" | "setup";

export type EmailStatus = {
  configured: boolean;
  connected: boolean;
  redirect_uri: string;
};

export type EmailPollResponse = {
  polled: number;
  matched: number;
  needs_review?: number;
  skipped_duplicates?: number;
  results: {
    lead_id: string;
    company: string;
    subject?: string;
    classification: string;
    stage?: string;
    confidence?: number;
    requires_review?: boolean;
  }[];
};

export type EmailMatch = {
  id: string;
  lead_id: string;
  gmail_thread_id: string;
  gmail_message_id?: string | null;
  classification: string;
  stage_updated_to: string | null;
  subject?: string | null;
  snippet?: string | null;
  confidence?: number | null;
  requires_review?: number | boolean;
  matched_at: string | null;
};

export type EmailDraft = {
  id: string;
  lead_id: string;
  draft_type: string;
  content: string;
  sent: number | boolean;
  created_at: string | null;
} | null;

export type OutreachDraftType = "linkedin_dm" | "cold_email" | "recruiter_note";

export type OutreachDraft = {
  id: string;
  lead_id: string;
  draft_type: OutreachDraftType | string;
  content: string;
  sent: number | boolean;
  sent_at?: string | null;
  created_at?: string | null;
  char_count?: number;
  word_count?: number;
  lead_company?: string;
  lead_role?: string;
  lead_stage?: string;
};

export type DraftOutreachResponse = {
  ok: boolean;
  lead_id: string;
  drafts: OutreachDraft[];
};

export type FeedPost = {
  id: string;
  source_platform: string;
  source_url: string;
  author: string | null;
  title: string | null;
  snippet: string | null;
  company_guess: string | null;
  role_guess: string | null;
  posted_at: string | null;
  fetched_at: string | null;
  dismissed?: number | boolean;
  lead_id: string | null;
  raw_json?: string | null;
};

export type SignalsRefreshResponse = {
  ok: boolean;
  fetched: number;
  new_count: number;
  platforms_searched: string[];
  errors?: string[];
  keywords?: string[];
  location?: string;
  role_used?: string | null;
  stale_dismissed?: number;
  paused?: Array<{ platform: string; until: string }>;
  x_handle?: string | null;
  linkedin_handle?: string | null;
  twitter_sources?: string[];
  linkedin_sources?: string[];
  twitter_timeline_kept?: number;
  linkedin_timeline_kept?: number;
  error?: string;
};
