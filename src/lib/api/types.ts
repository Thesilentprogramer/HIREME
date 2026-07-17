export type Lead = {
  id: string;
  company: string;
  role: string;
  source_platform: string;
  source_url: string;
  jd_raw: string;
  jd_summary: string | null;
  deadline: string | null;
  salary_range: string | null;
  location: string | null;
  remote: boolean;
  stage: string;
  fit_score: number | null;
  quality_score: number | null;
  hiring_manager_id: string | null;
  created_at: string | null;
  last_updated: string | null;
};

export type BootstrapResponse = {
  leads: Lead[];
  reminders: unknown[];
  agent_statuses: Record<string, unknown>;
  intel_feed: unknown[];
  metrics: {
    applied_this_week: number;
    in_interview: number;
    awaiting_response: number;
    outreach_sent: number;
    response_rate: number;
  };
};

export type ScrapeResponse = {
  accepted: number;
  rejected: number;
  duplicates: number;
  leads: Lead[];
  rejection_reasons: { company: string; role: string; reason: string }[];
};
