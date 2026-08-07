import { useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { Lead } from "@/lib/api/types";
import { ManualJobForm } from "@/features/intake/ManualJobForm";

type Props = {
  onAdded?: (lead: Lead) => void;
  compact?: boolean;
};

export function PasteJobUrlBar({ onAdded, compact }: Props) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [showManual, setShowManual] = useState(false);
  const [manualUrl, setManualUrl] = useState("");

  function showToast(message: string) {
    setToast(message);
    window.setTimeout(() => setToast(null), 4000);
  }

  async function submitUrl() {
    const trimmed = url.trim();
    if (!trimmed) return;
    setBusy(true);
    try {
      const res = await sidecarApi.intakeFromUrl(trimmed);
      if (res.lead) onAdded?.(res.lead);
      showToast(res.duplicate ? "Already in pipeline" : "Added to Saved");
      setUrl("");
      setShowManual(false);
    } catch (err) {
      setManualUrl(trimmed);
      setShowManual(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className={`flex gap-2 ${compact ? "flex-col sm:flex-row" : ""}`}>
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void submitUrl()}
          placeholder="Paste job URL…"
          className="min-w-0 flex-1 rounded-[var(--radius-sm)] border border-[var(--hairline)] bg-white px-3 py-2 text-sm"
        />
        <button
          type="button"
          disabled={busy || !url.trim()}
          onClick={() => void submitUrl()}
          className="notion-btn-primary shrink-0 px-4 py-2 text-sm"
        >
          {busy ? "Fetching…" : "Add job"}
        </button>
      </div>
      {toast && (
        <p className="text-xs text-emerald-700" role="status">
          {toast}
        </p>
      )}
      {showManual && (
        <ManualJobForm
          initialUrl={manualUrl}
          onCancel={() => setShowManual(false)}
          onAdded={(lead) => {
            onAdded?.(lead);
            showToast("Added to Saved");
            setShowManual(false);
            setUrl("");
          }}
        />
      )}
    </div>
  );
}
