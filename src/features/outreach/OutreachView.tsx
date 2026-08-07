import { useCallback, useEffect, useMemo, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { OutreachDraft } from "@/lib/api/types";

type Props = {
  onOpenLead?: (leadId: string) => void;
};

const TYPE_LABELS: Record<string, string> = {
  linkedin_dm: "LinkedIn DM",
  cold_email: "Cold email",
  recruiter_note: "Recruiter note",
};

export function OutreachView({ onOpenLead }: Props) {
  const [drafts, setDrafts] = useState<OutreachDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await sidecarApi.listPendingOutreach();
      setDrafts(res.drafts);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const grouped = useMemo(() => {
    const map = new Map<string, OutreachDraft[]>();
    for (const d of drafts) {
      const list = map.get(d.lead_id) ?? [];
      list.push(d);
      map.set(d.lead_id, list);
    }
    return Array.from(map.entries());
  }, [drafts]);

  async function copyDraft(draft: OutreachDraft) {
    try {
      await navigator.clipboard.writeText(draft.content);
      setCopiedId(draft.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      setError("Could not copy to clipboard");
    }
  }

  async function markSent(draft: OutreachDraft) {
    setBusyId(draft.id);
    setError(null);
    try {
      await sidecarApi.markOutreachSent(draft.lead_id, draft.id);
      setDrafts((prev) => prev.filter((d) => d.id !== draft.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="animate-fade-in space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="notion-page-title">Outreach</h1>
          <p className="mt-2 max-w-xl text-sm text-[var(--ink-muted)]">
            Pending LinkedIn DMs, cold emails, and recruiter notes. Copy, send manually, then mark
            sent.
          </p>
        </div>
        <button type="button" onClick={() => void refresh()} className="notion-btn-ghost text-xs">
          Refresh
        </button>
      </header>

      {loading && <p className="text-sm text-[var(--ink-muted)]">Loading…</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}

      {!loading && grouped.length === 0 && (
        <div className="notion-card px-6 py-10 text-center">
          <p className="text-sm text-[var(--ink-muted)]">No pending outreach drafts.</p>
          <p className="mt-2 text-xs text-[var(--ink-faint)]">
            Open a lead in Pipeline and click Generate outreach.
          </p>
        </div>
      )}

      <div className="space-y-4">
        {grouped.map(([leadId, items]) => {
          const first = items[0];
          return (
            <section key={leadId} className="notion-card p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-sm font-medium text-[var(--ink)]">
                    {first.lead_company ?? "Lead"} · {first.lead_role ?? ""}
                  </h2>
                  <p className="text-xs text-[var(--ink-faint)]">{items.length} draft(s)</p>
                </div>
                {onOpenLead && (
                  <button
                    type="button"
                    onClick={() => onOpenLead(leadId)}
                    className="text-xs text-[var(--primary)] hover:underline"
                  >
                    Open lead
                  </button>
                )}
              </div>
              <ul className="mt-3 space-y-3">
                {items.map((draft) => (
                  <li
                    key={draft.id}
                    className="rounded-[var(--radius-sm)] border border-[var(--hairline)] bg-[var(--canvas-soft)] p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-medium text-[var(--ink-muted)]">
                        {TYPE_LABELS[draft.draft_type] ?? draft.draft_type}
                      </span>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => void copyDraft(draft)}
                          className="text-[11px] text-[var(--primary)] hover:underline"
                        >
                          {copiedId === draft.id ? "Copied" : "Copy"}
                        </button>
                        <button
                          type="button"
                          disabled={busyId === draft.id}
                          onClick={() => void markSent(draft)}
                          className="text-[11px] text-[var(--ink-muted)] hover:underline"
                        >
                          Mark sent
                        </button>
                      </div>
                    </div>
                    <pre className="mt-2 max-h-32 overflow-y-auto whitespace-pre-wrap text-xs text-[var(--ink-secondary)]">
                      {draft.content}
                    </pre>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </div>
  );
}
