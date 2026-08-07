import type { Lead, Stage } from "@/lib/api/types";

export type DateAddedFilter = "all" | "7d" | "30d";

export type SmartFilterState = {
  search: string;
  matchMin: number;
  matchMax: number;
  stages: Stage[];
  remoteOnly: boolean;
  hasTailored: boolean | null;
  hasReceipt: boolean | null;
  platforms: string[];
  dateAdded: DateAddedFilter;
};

export const DEFAULT_FILTERS: SmartFilterState = {
  search: "",
  matchMin: 0,
  matchMax: 100,
  stages: [],
  remoteOnly: false,
  hasTailored: null,
  hasReceipt: null,
  platforms: [],
  dateAdded: "all",
};

export function isApplyReady(lead: Lead): boolean {
  return lead.stage === "saved" && Boolean(lead.tailored_resume_pdf);
}

function withinDateAdded(lead: Lead, filter: DateAddedFilter): boolean {
  if (filter === "all" || !lead.created_at) return true;
  const created = new Date(lead.created_at).getTime();
  const now = Date.now();
  const days = filter === "7d" ? 7 : 30;
  return now - created <= days * 24 * 60 * 60 * 1000;
}

export function applySmartFilters(leads: Lead[], filters: SmartFilterState): Lead[] {
  const q = filters.search.trim().toLowerCase();
  return leads.filter((lead) => {
    if (q) {
      const hay = `${lead.company} ${lead.role} ${lead.source_platform}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    const score = lead.match_score ?? 0;
    if (score < filters.matchMin || score > filters.matchMax) return false;
    if (filters.stages.length > 0 && !filters.stages.includes(lead.stage as Stage)) {
      return false;
    }
    if (filters.remoteOnly && !lead.remote) return false;
    if (filters.hasTailored === true && !lead.tailored_resume_pdf) return false;
    if (filters.hasTailored === false && lead.tailored_resume_pdf) return false;
    if (filters.hasReceipt === true && !lead.application_receipt) return false;
    if (filters.hasReceipt === false && lead.application_receipt) return false;
    if (
      filters.platforms.length > 0 &&
      !filters.platforms.includes(lead.source_platform)
    ) {
      return false;
    }
    if (!withinDateAdded(lead, filters.dateAdded)) return false;
    return true;
  });
}

export function uniquePlatforms(leads: Lead[]): string[] {
  return [...new Set(leads.map((l) => l.source_platform).filter(Boolean))].sort();
}
