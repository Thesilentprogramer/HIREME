import { useEffect, useMemo, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type {
  Company,
  EmailMatch,
  HiringManager,
  Lead,
  OutreachDraft,
  OutreachDraftType,
  TailorDraft,
} from "@/lib/api/types";
import { TailorApprovalModal } from "./TailorApprovalModal";

type Props = {
  leadId: string;
  onClose: () => void;
  onLeadUpdated?: (lead: Lead) => void;
  onRequestApply?: (lead: Lead) => void;
};

const OUTREACH_TABS: { id: OutreachDraftType; label: string; limitLabel: string }[] = [
  { id: "linkedin_dm", label: "LinkedIn DM", limitLabel: "≤300 chars" },
  { id: "cold_email", label: "Cold email", limitLabel: "≤150 words" },
  { id: "recruiter_note", label: "Recruiter note", limitLabel: "≤100 words" },
];

function wordCount(text: string): number {
  return text.trim().split(/\s+/).filter(Boolean).length;
}

function isSent(draft: OutreachDraft | undefined): boolean {
  return Boolean(draft && (draft.sent === true || draft.sent === 1));
}

export function LeadDetailPanel({ leadId, onClose, onLeadUpdated, onRequestApply }: Props) {
  const [lead, setLead] = useState<Lead | null>(null);
  const [company, setCompany] = useState<Company | null>(null);
  const [hm, setHm] = useState<HiringManager | null>(null);
  const [emailDraft, setEmailDraft] = useState<string | null>(null);
  const [emailMatches, setEmailMatches] = useState<EmailMatch[]>([]);
  const [outreachDrafts, setOutreachDrafts] = useState<OutreachDraft[]>([]);
  const [outreachTab, setOutreachTab] = useState<OutreachDraftType>("linkedin_dm");
  const [editContent, setEditContent] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tailorDraft, setTailorDraft] = useState<TailorDraft | null>(null);
  const [showTailorModal, setShowTailorModal] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const detail = await sidecarApi.getLead(leadId);
        if (cancelled) return;
        setLead(detail.lead);
        setCompany(detail.company);
        setHm(detail.hiring_manager);
        setEmailDraft(detail.email_draft?.content ?? null);
        setEmailMatches(detail.email_matches ?? []);
        const drafts = detail.outreach_drafts ?? [];
        setOutreachDrafts(drafts);
        const edits: Record<string, string> = {};
        for (const d of drafts) edits[d.draft_type] = d.content;
        setEditContent(edits);
        if (detail.lead.tailor_draft) {
          setTailorDraft(detail.lead.tailor_draft);
          setShowTailorModal(true);
        }

        const needsSummary = !detail.lead.jd_summary;
        const needsEnrich = !detail.company?.researched_at || !detail.hiring_manager;
        if (needsSummary || needsEnrich) setBusy(true);
        if (needsSummary) {
          const summed = await sidecarApi.summarise(leadId);
          if (cancelled) return;
          setLead(summed.lead);
          onLeadUpdated?.(summed.lead);
        }
        if (needsEnrich) {
          const enriched = await sidecarApi.enrich(leadId);
          if (cancelled) return;
          setLead(enriched.lead);
          setCompany(enriched.company);
          setHm(enriched.hiring_manager);
          onLeadUpdated?.(enriched.lead);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (!cancelled) {
          setLoading(false);
          setBusy(false);
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [leadId]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeDraft = useMemo(
    () => outreachDrafts.find((d) => d.draft_type === outreachTab),
    [outreachDrafts, outreachTab],
  );
  const activeContent = editContent[outreachTab] ?? activeDraft?.content ?? "";

  async function tailor() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.tailorResume(leadId);
      setLead(res.lead);
      onLeadUpdated?.(res.lead);
      if (res.draft) {
        setTailorDraft(res.draft);
        setShowTailorModal(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  function markApplied() {
    if (lead) onRequestApply?.(lead);
  }

  async function draftEmail() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.draftEmail(leadId);
      setEmailDraft(res.content);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function generateOutreach() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.draftOutreach(leadId);
      setOutreachDrafts(res.drafts);
      const edits: Record<string, string> = {};
      for (const d of res.drafts) edits[d.draft_type] = d.content;
      setEditContent(edits);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft() {
    if (!activeDraft) return;
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.updateOutreachDraft(leadId, activeDraft.id, activeContent);
      setOutreachDrafts((prev) =>
        prev.map((d) => (d.id === res.draft.id ? { ...d, ...res.draft } : d)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function copyDraft() {
    try {
      await navigator.clipboard.writeText(activeContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setError("Could not copy to clipboard");
    }
  }

  async function markSent() {
    if (!activeDraft) return;
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.markOutreachSent(leadId, activeDraft.id);
      setOutreachDrafts((prev) =>
        prev.map((d) => (d.id === res.draft.id ? { ...d, ...res.draft } : d)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const applyUrl = lead?.apply_url || lead?.source_url;
  const counter =
    outreachTab === "linkedin_dm"
      ? `${activeContent.length} / 300 chars`
      : `${wordCount(activeContent)} words`;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/20" onClick={onClose}>
      <aside
        className="flex h-full w-full max-w-lg flex-col border-l border-[var(--hairline)] bg-[var(--canvas)] shadow-xl animate-slide-in"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-start justify-between border-b border-[var(--hairline)] px-6 py-5">
          <div>
            <p className="text-xs text-[var(--ink-faint)]">Lead</p>
            <h2 className="mt-1 font-display text-2xl text-[var(--ink)]">{lead?.company ?? "…"}</h2>
            <p className="text-sm text-[var(--ink-muted)]">{lead?.role}</p>
          </div>
          <button type="button" onClick={onClose} className="notion-btn-ghost text-xs">
            Close
          </button>
        </header>

        <div className="flex flex-wrap gap-2 border-b border-[var(--hairline)] px-6 py-3">
          {applyUrl && (
            <a href={applyUrl} target="_blank" rel="noreferrer" className="notion-btn-primary text-xs">
              Open apply
            </a>
          )}
          <button type="button" onClick={() => void tailor()} disabled={busy} className="notion-btn-ghost text-xs">
            Tailor resume
          </button>
          <button
            type="button"
            onClick={() => void generateOutreach()}
            disabled={busy}
            className="notion-btn-ghost text-xs"
          >
            Generate outreach
          </button>
          <button type="button" onClick={() => void draftEmail()} disabled={busy} className="notion-btn-ghost text-xs">
            Draft follow-up
          </button>
          {lead?.tailored_resume_pdf && (
            <a href={sidecarApi.resumePdfUrl(leadId)} target="_blank" rel="noreferrer" className="notion-btn-ghost text-xs">
              PDF
            </a>
          )}
          <button type="button" onClick={markApplied} className="notion-btn-ghost text-xs">
            Mark applied
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5 text-sm">
          {loading && <p className="text-[var(--ink-muted)]">Loading…</p>}
          {error && <p className="text-red-600">{error}</p>}
          {busy && <p className="text-xs text-[var(--primary)]">Working…</p>}

          {lead?.tailor_draft && !showTailorModal && (
            <div className="notion-card border-amber-200 bg-amber-50/50 px-4 py-3 text-xs">
              <p className="text-[var(--ink-secondary)]">Tailored draft pending approval.</p>
              <button
                type="button"
                onClick={() => {
                  setTailorDraft(lead.tailor_draft);
                  setShowTailorModal(true);
                }}
                className="mt-2 text-[var(--primary)] hover:underline"
              >
                Resume review
              </button>
            </div>
          )}

          <section>
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-medium text-[var(--ink-faint)]">Outreach</h3>
              {!outreachDrafts.length && (
                <button
                  type="button"
                  onClick={() => void generateOutreach()}
                  disabled={busy}
                  className="text-xs text-[var(--primary)] hover:underline"
                >
                  Generate
                </button>
              )}
            </div>
            {outreachDrafts.length > 0 ? (
              <div className="mt-2 space-y-3">
                <div className="flex gap-1">
                  {OUTREACH_TABS.map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setOutreachTab(tab.id)}
                      className={`rounded-[var(--radius-sm)] px-2 py-1 text-[11px] ${
                        outreachTab === tab.id
                          ? "bg-[var(--sidebar-active)] font-medium text-[var(--ink)]"
                          : "text-[var(--ink-muted)] hover:bg-[var(--canvas-soft)]"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
                <p className="text-[10px] text-[var(--ink-faint)]">
                  {OUTREACH_TABS.find((t) => t.id === outreachTab)?.limitLabel} · {counter}
                  {isSent(activeDraft) && " · Sent"}
                </p>
                <textarea
                  value={activeContent}
                  onChange={(e) =>
                    setEditContent((prev) => ({ ...prev, [outreachTab]: e.target.value }))
                  }
                  rows={8}
                  className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] bg-[var(--canvas-soft)] p-3 text-xs text-[var(--ink-secondary)]"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void saveDraft()}
                    disabled={busy || !activeDraft}
                    className="notion-btn-ghost text-xs"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => void copyDraft()}
                    disabled={!activeContent}
                    className="notion-btn-ghost text-xs"
                  >
                    {copied ? "Copied" : "Copy"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void markSent()}
                    disabled={busy || !activeDraft || isSent(activeDraft)}
                    className="notion-btn-ghost text-xs"
                  >
                    Mark sent
                  </button>
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-[var(--ink-muted)]">
                Generate LinkedIn DM, cold email, and recruiter note from this lead.
              </p>
            )}
          </section>

          {emailMatches.length > 0 && (
            <section>
              <h3 className="text-xs font-medium text-[var(--ink-faint)]">Email matches</h3>
              <ul className="mt-2 space-y-2">
                {emailMatches.slice(0, 5).map((m) => (
                  <li
                    key={m.id}
                    className="rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-xs"
                  >
                    <span className="font-medium text-[var(--ink-muted)]">{m.classification}</span>
                    {m.stage_updated_to && (
                      <span className="ml-2 text-[var(--primary)]">→ {m.stage_updated_to}</span>
                    )}
                    {m.requires_review ? (
                      <span className="ml-2 text-amber-600">needs review</span>
                    ) : null}
                    {m.subject && (
                      <p className="mt-1 text-[var(--ink-secondary)]">{m.subject}</p>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {emailDraft && (
            <section>
              <h3 className="text-xs font-medium text-[var(--ink-faint)]">Follow-up email</h3>
              <pre className="mt-2 whitespace-pre-wrap rounded-[var(--radius-sm)] bg-[var(--canvas-soft)] p-3 text-xs text-[var(--ink-secondary)]">
                {emailDraft}
              </pre>
            </section>
          )}

          {lead && (
            <>
              <section>
                <h3 className="text-xs font-medium text-[var(--ink-faint)]">Role</h3>
                <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[var(--ink-secondary)]">
                  <dt className="text-[var(--ink-faint)]">Location</dt>
                  <dd>
                    {lead.location ?? "—"}
                    {lead.remote ? " · Remote" : ""}
                  </dd>
                  <dt className="text-stone-500">Match</dt>
                  <dd>{lead.match_score != null ? `${lead.match_score}%` : "—"}</dd>
                  <dt className="text-stone-500">Salary</dt>
                  <dd>{lead.salary_range ?? "—"}</dd>
                </dl>
              </section>

              <section>
                <h3 className="text-[10px] font-semibold uppercase tracking-widest text-stone-500">JD</h3>
                <p className="mt-2 whitespace-pre-wrap text-stone-300">
                  {lead.jd_summary || lead.jd_raw.slice(0, 2000) || "—"}
                </p>
              </section>

              {lead.application_receipt && (
                <section>
                  <h3 className="text-xs font-medium text-[var(--ink-faint)]">Application receipt</h3>
                  <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs text-[var(--ink-secondary)]">
                    <dt className="text-[var(--ink-faint)]">Submitted</dt>
                    <dd>{lead.applied_at ? new Date(lead.applied_at).toLocaleString() : "—"}</dd>
                    <dt className="text-[var(--ink-faint)]">Résumé</dt>
                    <dd>{lead.application_receipt.tailored_resume_pdf ? "Tailored PDF" : "—"}</dd>
                    {lead.application_receipt.user_notes && (
                      <>
                        <dt className="text-[var(--ink-faint)]">Notes</dt>
                        <dd>{lead.application_receipt.user_notes}</dd>
                      </>
                    )}
                  </dl>
                </section>
              )}

              <section>
                <h3 className="text-[10px] font-semibold uppercase tracking-widest text-stone-500">Company</h3>
                {company ? (
                  <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-stone-300">
                    <dt className="text-stone-500">Funding</dt>
                    <dd>{company.funding_stage ?? "—"}</dd>
                    <dt className="text-stone-500">Stack</dt>
                    <dd>{company.tech_stack?.join(", ") || "—"}</dd>
                  </dl>
                ) : (
                  <p className="mt-2 text-stone-500">Enriching…</p>
                )}
              </section>

              <section>
                <h3 className="text-[10px] font-semibold uppercase tracking-widest text-stone-500">
                  Hiring manager
                </h3>
                {hm ? (
                  <div className="mt-2 space-y-1 text-stone-300">
                    <p className="font-medium text-stone-100">{hm.name}</p>
                    <p className="text-stone-400">{hm.title ?? "—"}</p>
                    {hm.linkedin_url && (
                      <a href={hm.linkedin_url} target="_blank" rel="noreferrer" className="text-cyan-400 hover:underline">
                        LinkedIn
                      </a>
                    )}
                  </div>
                ) : (
                  <p className="mt-2 text-stone-500">Searching…</p>
                )}
              </section>
            </>
          )}
        </div>
      </aside>

      {showTailorModal && lead && tailorDraft && (
        <TailorApprovalModal
          lead={lead}
          draft={tailorDraft}
          onClose={() => setShowTailorModal(false)}
          onApproved={(updated) => {
            setLead(updated);
            setTailorDraft(null);
            setShowTailorModal(false);
            onLeadUpdated?.(updated);
          }}
          onDraftUpdated={(updated, draft) => {
            setLead(updated);
            setTailorDraft(draft);
            onLeadUpdated?.(updated);
          }}
        />
      )}
    </div>
  );
}
