import { useLeads } from "./useLeads";

export function LeadListPage() {
  const { leads, loading, scraping, error, lastScrape, scrape, refresh } = useLeads();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void scrape()}
          disabled={scraping}
          className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
        >
          {scraping ? "Scraping…" : "Scrape now"}
        </button>
        <button
          type="button"
          onClick={() => void refresh()}
          className="rounded-lg border border-stone-700 px-4 py-2 text-sm text-stone-300 hover:bg-stone-900"
        >
          Refresh
        </button>
        {lastScrape && <span className="text-sm text-stone-400">{lastScrape}</span>}
      </div>

      {error && (
        <div className="rounded-lg border border-red-900/60 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          {error}
          <p className="mt-1 text-xs text-red-300/80">
            Is the sidecar running on http://127.0.0.1:8472?
          </p>
        </div>
      )}

      {loading ? (
        <p className="text-sm text-stone-500">Loading leads…</p>
      ) : leads.length === 0 ? (
        <div className="rounded-xl border border-dashed border-stone-700 px-6 py-12 text-center">
          <p className="text-stone-300">No leads yet</p>
          <p className="mt-1 text-sm text-stone-500">
            Hit Scrape now to run the Wellfound adapter through LeadIntake.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-stone-800 rounded-xl border border-stone-800">
          {leads.map((lead) => (
            <li key={lead.id} className="px-4 py-4 hover:bg-stone-900/50">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="font-medium text-stone-100">
                    {lead.company} · {lead.role}
                  </h2>
                  <p className="mt-1 text-sm text-stone-400">
                    {lead.location ?? "—"}
                    {lead.remote ? " · Remote" : ""}
                    {lead.salary_range ? ` · ${lead.salary_range}` : ""}
                  </p>
                  {lead.jd_summary && (
                    <p className="mt-2 line-clamp-2 text-sm text-stone-300">{lead.jd_summary}</p>
                  )}
                </div>
                <div className="shrink-0 text-right">
                  <span className="rounded-full bg-stone-800 px-2 py-0.5 text-xs text-stone-300">
                    {lead.source_platform}
                  </span>
                  <p className="mt-2 text-xs uppercase tracking-wide text-stone-500">{lead.stage}</p>
                  <a
                    href={lead.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-block text-xs text-emerald-400 hover:underline"
                  >
                    Open
                  </a>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
