import { useCallback, useEffect, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { EmailMatch, EmailStatus } from "@/lib/api/types";

export function EmailView() {
  const [status, setStatus] = useState<EmailStatus | null>(null);
  const [polling, setPolling] = useState(false);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [matches, setMatches] = useState<EmailMatch[]>([]);

  const refresh = useCallback(async () => {
    try {
      const s = await sidecarApi.emailStatus();
      setStatus(s);
      const m = await sidecarApi.listEmailMatches();
      setMatches(m.matches);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  function connect() {
    window.open(sidecarApi.gmailAuthStartUrl(), "_blank");
  }

  async function poll() {
    setPolling(true);
    setError(null);
    try {
      const res = await sidecarApi.emailPoll();
      setResult(
        `Polled ${res.polled} · matched ${res.matched}` +
          (res.needs_review != null ? ` · review ${res.needs_review}` : ""),
      );
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setPolling(false);
    }
  }

  async function review(matchId: string, applyStage: boolean) {
    setError(null);
    try {
      await sidecarApi.reviewEmailMatch(matchId, applyStage);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const pendingReview = matches.filter((m) => m.requires_review);

  return (
    <div className="animate-fade-in space-y-8">
      <header>
        <h1 className="notion-page-title">Email</h1>
        <p className="mt-2 text-sm text-[var(--ink-muted)]">
          Connect Gmail to classify application replies and draft follow-ups.
        </p>
      </header>

      {error && (
        <div className="notion-card border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
      )}

      <section className="notion-card space-y-4 p-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-[var(--ink)]">Gmail connection</p>
            <p className="text-xs text-[var(--ink-muted)]">
              {status?.configured
                ? status.connected
                  ? "Connected — inbox polling enabled"
                  : "Not connected"
                : "Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env"}
            </p>
          </div>
          <span
            className={`h-2.5 w-2.5 rounded-full ${status?.connected ? "bg-[var(--primary)]" : "bg-[var(--hairline)]"}`}
          />
        </div>

        {status?.configured && !status.connected && (
          <button type="button" onClick={connect} className="notion-btn-primary">
            Connect Gmail
          </button>
        )}

        {status?.connected && (
          <button type="button" disabled={polling} onClick={() => void poll()} className="notion-btn-primary">
            {polling ? "Polling…" : "Poll inbox now"}
          </button>
        )}

        {result && <p className="text-xs text-[var(--ink-muted)]">{result}</p>}
      </section>

      {pendingReview.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-medium text-[var(--ink)]">
            Needs review ({pendingReview.length})
          </h2>
          {pendingReview.map((m) => (
            <div key={m.id} className="notion-card p-4 text-sm">
              <p className="font-medium text-[var(--ink)]">{m.subject || m.classification}</p>
              <p className="mt-1 text-xs text-[var(--ink-muted)]">
                {m.classification}
                {m.confidence != null ? ` · ${(m.confidence * 100).toFixed(0)}%` : ""}
              </p>
              {m.snippet && (
                <p className="mt-2 line-clamp-2 text-xs text-[var(--ink-secondary)]">{m.snippet}</p>
              )}
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  onClick={() => void review(m.id, true)}
                  className="notion-btn-primary text-xs"
                >
                  Apply stage
                </button>
                <button
                  type="button"
                  onClick={() => void review(m.id, false)}
                  className="notion-btn-ghost text-xs"
                >
                  Dismiss
                </button>
              </div>
            </div>
          ))}
        </section>
      )}

      {matches.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-medium text-[var(--ink)]">Recent matches</h2>
          <ul className="space-y-2">
            {matches.slice(0, 20).map((m) => (
              <li key={m.id} className="rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-xs">
                <span className="font-medium text-[var(--ink-muted)]">{m.classification}</span>
                {m.stage_updated_to && (
                  <span className="ml-2 text-[var(--primary)]">→ {m.stage_updated_to}</span>
                )}
                <span className="ml-2 text-[var(--ink-faint)]">{m.subject}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
