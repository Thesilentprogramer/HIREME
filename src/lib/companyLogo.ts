import type { Lead } from "@/lib/api/types";

export function companyDomain(lead: Pick<Lead, "apply_url" | "source_url" | "company">): string | null {
  for (const raw of [lead.apply_url, lead.source_url]) {
    if (!raw) continue;
    try {
      const host = new URL(raw).hostname.replace(/^www\./, "");
      if (host && host.includes(".")) return host;
    } catch {
      /* ignore */
    }
  }
  const slug = lead.company.trim().toLowerCase().replace(/[^a-z0-9]/g, "");
  if (slug.length >= 3) return `${slug}.com`;
  return null;
}

export function faviconUrl(domain: string): string {
  return `https://www.google.com/s2/favicons?domain=${encodeURIComponent(domain)}&sz=64`;
}

export function initialsFor(company: string): string {
  const parts = company.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 1).toUpperCase();
  return (parts[0][0] + parts[1][0]).toUpperCase();
}

export function avatarColor(company: string): string {
  let hash = 0;
  for (let i = 0; i < company.length; i++) {
    hash = company.charCodeAt(i) + ((hash << 5) - hash);
  }
  const hue = Math.abs(hash) % 360;
  return `hsl(${hue} 45% 42%)`;
}

export type MatchTier = "excellent" | "great" | "good" | "neutral";

export function matchTier(score: number | null | undefined): MatchTier {
  if (score == null) return "neutral";
  if (score >= 90) return "excellent";
  if (score >= 75) return "great";
  if (score >= 60) return "good";
  return "neutral";
}

export function matchLabel(tier: MatchTier): string {
  switch (tier) {
    case "excellent":
      return "Excellent";
    case "great":
      return "Great";
    case "good":
      return "Good";
    default:
      return "";
  }
}
