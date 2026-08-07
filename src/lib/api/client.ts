import type {
  BootstrapResponse,
  DraftOutreachResponse,
  EmailMatch,
  EmailPollResponse,
  EmailStatus,
  EnrichResponse,
  FeedPost,
  Lead,
  LeadDetailResponse,
  MatchResponse,
  OnboardingState,
  OutreachDraft,
  ScrapeResponse,
  SignalsRefreshResponse,
  TailorResponse,
  IntakeLeadResponse,
  SchedulerSettings,
  AppSettings,
  UserProfile,
} from "./types";

// Dev: same-origin via Vite proxy (avoids Safari localhost≠127.0.0.1 CORS).
// Prod / Tauri: hit the sidecar directly unless VITE_SIDECAR_URL is set.
const BASE =
  import.meta.env.VITE_SIDECAR_URL?.toString() ??
  (import.meta.env.DEV ? "" : "http://127.0.0.1:8472");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const sidecarApi = {
  bootstrap(): Promise<BootstrapResponse> {
    return request("/api/bootstrap");
  },
  listLeads(): Promise<{ leads: Lead[] }> {
    return request("/api/leads");
  },
  getLead(id: string): Promise<LeadDetailResponse> {
    return request(`/api/leads/${id}`);
  },
  patchStage(id: string, stage: string): Promise<{ lead: Lead }> {
    return request(`/api/leads/${id}/stage`, {
      method: "PATCH",
      body: JSON.stringify({ stage }),
    });
  },
  applyLead(
    id: string,
    body: { confirmed: boolean; user_notes?: string },
  ): Promise<{ ok: boolean; lead: Lead }> {
    return request(`/api/leads/${id}/apply`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  intakeFromUrl(url: string): Promise<IntakeLeadResponse> {
    return request("/api/leads/from-url", {
      method: "POST",
      body: JSON.stringify({ url }),
    });
  },
  intakeManual(body: {
    company: string;
    role: string;
    jd_raw: string;
    apply_url?: string;
    source_url?: string;
  }): Promise<IntakeLeadResponse> {
    return request("/api/leads/manual", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  enrich(id: string): Promise<EnrichResponse> {
    return request(`/api/leads/${id}/enrich`, { method: "POST", body: "{}" });
  },
  summarise(id: string): Promise<{ ok: boolean; cached: boolean; lead: Lead }> {
    return request(`/api/leads/${id}/summarise`, { method: "POST", body: "{}" });
  },
  tailorResume(id: string): Promise<TailorResponse> {
    return request(`/api/leads/${id}/tailor-resume`, { method: "POST", body: "{}" });
  },
  approveTailor(id: string): Promise<TailorResponse> {
    return request(`/api/leads/${id}/tailor-resume/approve`, { method: "POST", body: "{}" });
  },
  regenerateTailor(
    id: string,
    body: { user_note?: string },
  ): Promise<TailorResponse> {
    return request(`/api/leads/${id}/tailor-resume/regenerate`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  resumePdfUrl(id: string): string {
    return `${BASE}/api/leads/${id}/resume.pdf`;
  },
  scrape(body?: {
    platforms?: string[];
    keywords?: string[];
    location?: string;
  }): Promise<ScrapeResponse> {
    return request("/api/agents/scrape", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    });
  },
  match(body?: { platforms?: string[] }): Promise<MatchResponse> {
    return request("/api/agents/match", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    });
  },
  health(): Promise<{ status: string }> {
    return request("/api/health");
  },
  patchProfile(body: Partial<UserProfile>): Promise<UserProfile> {
    return request("/api/profile", { method: "PATCH", body: JSON.stringify(body) });
  },
  uploadResume(file: File): Promise<{ ok: boolean; profile: UserProfile }> {
    const form = new FormData();
    form.append("file", file);
    return request("/api/profile/resume", { method: "POST", body: form });
  },
  onboardingStatus(): Promise<OnboardingState> {
    return request("/api/onboarding/status");
  },
  onboardingInstall(): Promise<{ ok: boolean; message?: string }> {
    return request("/api/onboarding/install", { method: "POST", body: "{}" });
  },
  onboardingDoctor(): Promise<{
    installed: boolean;
    channels: { name: string; healthy: boolean; detail: string }[];
  }> {
    return request("/api/onboarding/doctor", { method: "POST", body: "{}" });
  },
  onboardingComplete(body?: {
    skipped_auth?: string[];
    platforms_ready?: string[];
  }): Promise<OnboardingState> {
    return request("/api/onboarding/complete", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    });
  },
  emailStatus(): Promise<EmailStatus> {
    return request("/api/email/status");
  },
  gmailAuthStartUrl(): string {
    return `${BASE}/oauth/google/start`;
  },
  emailPoll(): Promise<EmailPollResponse> {
    return request("/api/email/poll", { method: "POST", body: "{}" });
  },
  listEmailMatches(): Promise<{ matches: EmailMatch[] }> {
    return request("/api/email/matches");
  },
  reviewEmailMatch(
    matchId: string,
    applyStage = true,
  ): Promise<{ ok: boolean; match: EmailMatch; lead: Lead | null }> {
    return request(`/api/email/matches/${matchId}/review`, {
      method: "POST",
      body: JSON.stringify({ apply_stage: applyStage }),
    });
  },
  draftEmail(leadId: string): Promise<{ ok: boolean; content: string }> {
    return request(`/api/leads/${leadId}/draft-email`, { method: "POST", body: "{}" });
  },
  draftOutreach(
    leadId: string,
    draftTypes?: string[],
  ): Promise<DraftOutreachResponse> {
    return request("/api/agents/draft", {
      method: "POST",
      body: JSON.stringify({ lead_id: leadId, draft_types: draftTypes }),
    });
  },
  listOutreachDrafts(leadId: string): Promise<{ drafts: OutreachDraft[] }> {
    return request(`/api/leads/${leadId}/outreach-drafts`);
  },
  listPendingOutreach(): Promise<{ drafts: OutreachDraft[] }> {
    return request("/api/outreach/pending");
  },
  updateOutreachDraft(
    leadId: string,
    draftId: string,
    content: string,
  ): Promise<{ ok: boolean; draft: OutreachDraft }> {
    return request(`/api/leads/${leadId}/outreach-drafts/${draftId}`, {
      method: "PATCH",
      body: JSON.stringify({ content }),
    });
  },
  markOutreachSent(
    leadId: string,
    draftId: string,
  ): Promise<{ ok: boolean; draft: OutreachDraft }> {
    return request(`/api/leads/${leadId}/outreach-drafts/${draftId}/mark-sent`, {
      method: "POST",
      body: "{}",
    });
  },
  listSignals(): Promise<{ posts: FeedPost[] }> {
    return request("/api/signals");
  },
  refreshSignals(): Promise<SignalsRefreshResponse> {
    return request("/api/signals/refresh", { method: "POST", body: "{}" });
  },
  dismissSignal(postId: string): Promise<{ ok: boolean; post: FeedPost }> {
    return request(`/api/signals/${postId}/dismiss`, { method: "POST", body: "{}" });
  },
  saveSignal(postId: string): Promise<{
    ok: boolean;
    lead_id: string;
    lead: Lead;
    post: FeedPost;
    already_saved?: boolean;
  }> {
    return request(`/api/signals/${postId}/save`, { method: "POST", body: "{}" });
  },
  getSchedulerSettings(): Promise<SchedulerSettings> {
    return request("/api/settings/scheduler");
  },
  patchSchedulerSettings(body: {
    match_enabled?: boolean;
    match_interval_hours?: number;
    email_poll_enabled?: boolean;
    email_poll_interval_minutes?: number;
    boards_enabled?: boolean;
    boards_interval_hours?: number;
  }): Promise<SchedulerSettings> {
    return request("/api/settings/scheduler", {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },
  boardsScrape(): Promise<ScrapeResponse & { boards_polled?: number; jobs_fetched?: number }> {
    return request("/api/agents/boards-scrape", { method: "POST", body: "{}" });
  },
  getAppSettings(): Promise<AppSettings> {
    return request("/api/settings/app");
  },
  patchAppSettings(body: Partial<AppSettings>): Promise<AppSettings> {
    return request("/api/settings/app", {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },
};
