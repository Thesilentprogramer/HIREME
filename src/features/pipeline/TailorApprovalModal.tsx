import { useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { Lead, TailorDraft } from "@/lib/api/types";

type Props = {
  lead: Lead;
  draft: TailorDraft;
  onClose: () => void;
  onApproved: (lead: Lead) => void;
  onDraftUpdated: (lead: Lead, draft: TailorDraft) => void;
};

export function TailorApprovalModal({
  lead,
  draft,
  onClose,
  onApproved,
  onDraftUpdated,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [userNote, setUserNote] = useState("");
  const [showReview, setShowReview] = useState(false);

  async function approve() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.approveTailor(lead.id);
      onApproved(res.lead);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function regenerate() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.regenerateTailor(lead.id, {
        user_note: userNote.trim() || undefined,
      });
      if (res.draft) onDraftUpdated(res.lead, res.draft);
      setUserNote("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" onClick={onClose}>
      <div
        className="notion-card flex max-h-[90vh] w-full max-w-lg flex-col shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="border-b border-[var(--hairline)] px-6 py-4">
          <h2 className="font-display text-xl text-[var(--ink)]">Review tailored résumé</h2>
          <p className="mt-1 text-sm text-[var(--ink-muted)]">
            {lead.company} · {lead.role}
          </p>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto px-6 py-4 text-sm">
          <section>
            <h3 className="text-xs font-medium text-[var(--ink-faint)]">Summary</h3>
            <p className="mt-1 text-[var(--ink-secondary)]">{draft.summary}</p>
          </section>
          <section>
            <h3 className="text-xs font-medium text-[var(--ink-faint)]">Skills</h3>
            <p className="mt-1 text-[var(--ink-secondary)]">{draft.skills.join(" · ")}</p>
          </section>
          <section>
            <h3 className="text-xs font-medium text-[var(--ink-faint)]">Experience</h3>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-[var(--ink-secondary)]">
              {draft.experience.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
          </section>
          <section>
            <h3 className="text-xs font-medium text-[var(--ink-faint)]">Cover note</h3>
            <p className="mt-1 text-[var(--ink-secondary)]">{draft.cover_note}</p>
          </section>

          {draft.review && (
            <section>
              <button
                type="button"
                onClick={() => setShowReview((v) => !v)}
                className="text-xs text-[var(--primary)] hover:underline"
              >
                {showReview ? "Hide reviewer notes" : "Show reviewer notes"}
              </button>
              {showReview && (
                <div className="mt-2 rounded-[var(--radius-sm)] bg-[var(--canvas-soft)] p-3 text-xs">
                  {draft.review.suggestions.length > 0 && (
                    <ul className="list-disc space-y-1 pl-4 text-[var(--ink-muted)]">
                      {draft.review.suggestions.map((s) => (
                        <li key={s}>{s}</li>
                      ))}
                    </ul>
                  )}
                  {draft.review.gaps.length > 0 && (
                    <p className="mt-2 text-[var(--ink-faint)]">
                      Gaps: {draft.review.gaps.join("; ")}
                    </p>
                  )}
                </div>
              )}
            </section>
          )}

          <label className="block text-xs">
            <span className="text-[var(--ink-muted)]">Regenerate guidance (optional)</span>
            <textarea
              value={userNote}
              onChange={(e) => setUserNote(e.target.value)}
              rows={2}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              placeholder="e.g. emphasize distributed systems experience"
            />
          </label>

          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>

        <footer className="flex justify-end gap-2 border-t border-[var(--hairline)] px-6 py-4">
          <button type="button" onClick={onClose} className="notion-btn-ghost">
            Cancel
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void regenerate()}
            className="notion-btn-ghost"
          >
            {busy ? "Working…" : "Regenerate"}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void approve()}
            className="notion-btn-primary"
          >
            {busy ? "Compiling…" : "Approve & compile"}
          </button>
        </footer>
      </div>
    </div>
  );
}
