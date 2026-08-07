import { useState } from "react";
import type { Lead } from "@/lib/api/types";
import { sidecarApi } from "@/lib/api/client";

type Props = {
  lead: Lead;
  onClose: () => void;
  onApplied: (lead: Lead) => void;
};

export function ApplicationReceiptModal({ lead, onClose, onApplied }: Props) {
  const [confirmed, setConfirmed] = useState(false);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (!confirmed) return;
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.applyLead(lead.id, {
        confirmed: true,
        user_notes: notes || undefined,
      });
      onApplied(res.lead);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
      <div
        className="notion-card w-full max-w-md p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 className="font-display text-xl text-[var(--ink)]">Application receipt</h2>
        <p className="mt-1 text-sm text-[var(--ink-muted)]">
          {lead.company} · {lead.role}
        </p>

        <dl className="mt-4 space-y-2 rounded-[var(--radius-sm)] bg-[var(--canvas-soft)] p-3 text-xs">
          <div className="flex justify-between gap-4">
            <dt className="text-[var(--ink-faint)]">Apply URL</dt>
            <dd className="truncate text-right text-[var(--ink-secondary)]">
              {lead.apply_url || lead.source_url}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-[var(--ink-faint)]">Tailored résumé</dt>
            <dd className="text-[var(--ink-secondary)]">
              {lead.tailored_resume_pdf ? "Yes" : "Not generated"}
            </dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-[var(--ink-faint)]">Cover note</dt>
            <dd className="text-[var(--ink-secondary)]">{lead.cover_note ? "Included" : "—"}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-[var(--ink-faint)]">Match score</dt>
            <dd className="text-[var(--ink-secondary)]">
              {lead.match_score != null ? `${lead.match_score}%` : "—"}
            </dd>
          </div>
        </dl>

        <label className="mt-4 flex items-start gap-2 text-sm text-[var(--ink-secondary)]">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
            className="mt-0.5"
          />
          I submitted this application
        </label>

        <label className="mt-3 block text-sm">
          <span className="text-[var(--ink-muted)]">Notes (optional)</span>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            rows={2}
            className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
            placeholder="Anything to remember for next time…"
          />
        </label>

        {error && <p className="mt-2 text-sm text-red-600">{error}</p>}

        <div className="mt-5 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="notion-btn-ghost">
            Cancel
          </button>
          <button
            type="button"
            disabled={!confirmed || busy}
            onClick={() => void submit()}
            className="notion-btn-primary"
          >
            {busy ? "Saving…" : "Confirm applied"}
          </button>
        </div>
      </div>
    </div>
  );
}
