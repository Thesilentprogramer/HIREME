import type { BootstrapResponse, Lead, ScrapeResponse } from "./types";

const BASE =
  import.meta.env.VITE_SIDECAR_URL?.toString() ?? "http://127.0.0.1:8472";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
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
  health(): Promise<{ status: string }> {
    return request("/api/health");
  },
};
