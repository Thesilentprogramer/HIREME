import { useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { Lead } from "@/lib/api/types";

type Props = {
  initialUrl?: string;
  onCancel: () => void;
  onAdded: (lead: Lead) => void;
};

export function ManualJobForm({ initialUrl = "", onCancel, onAdded }: Props) {
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [jdRaw, setJdRaw] = useState("");
  const [applyUrl, setApplyUrl] = useState(initialUrl);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (!company.trim() || !role.trim() || jdRaw.trim().length < 80) {
      setError("Company, role, and job description (80+ chars) are required.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.intakeManual({
        company: company.trim(),
        role: role.trim(),
        jd_raw: jdRaw.trim(),
        apply_url: applyUrl.trim() || undefined,
        source_url: applyUrl.trim() || undefined,
      });
      if (res.lead) onAdded(res.lead);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="notion-card space-y-3 border-amber-200 bg-amber-50/50 p-4">
      <p className="text-sm font-medium text-[var(--ink)]">Add job manually</p>
      <p className="text-xs text-[var(--ink-muted)]">
        Could not fetch from URL — enter details below.
      </p>
      <input
        value={company}
        onChange={(e) => setCompany(e.target.value)}
        placeholder="Company"
        className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
      />
      <input
        value={role}
        onChange={(e) => setRole(e.target.value)}
        placeholder="Role title"
        className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
      />
      <input
        value={applyUrl}
        onChange={(e) => setApplyUrl(e.target.value)}
        placeholder="Apply URL (optional)"
        className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
      />
      <textarea
        value={jdRaw}
        onChange={(e) => setJdRaw(e.target.value)}
        rows={5}
        placeholder="Paste job description…"
        className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
      />
      {error && <p className="text-xs text-red-600">{error}</p>}
      <div className="flex gap-2">
        <button type="button" onClick={onCancel} className="notion-btn-ghost text-xs">
          Cancel
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void submit()}
          className="notion-btn-primary text-xs"
        >
          {busy ? "Saving…" : "Save to pipeline"}
        </button>
      </div>
    </div>
  );
}
