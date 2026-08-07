import { useCallback, useEffect, useMemo, useState } from "react";
import { PasteJobUrlBar } from "@/features/intake/PasteJobUrlBar";
import { LeadCard } from "@/components/leads/LeadCard";
import { sidecarApi } from "@/lib/api/client";
import type { BootstrapResponse, UserProfile } from "@/lib/api/types";
import { isApplyReady } from "@/features/pipeline/leadFilters";

type Props = {
  profile: UserProfile;
  onFindMatches: () => void;
  matching: boolean;
  lastResult: string | null;
  onOpenLead?: (leadId: string) => void;
};

export function HomeView({
  profile,
  onFindMatches,
  matching,
  lastResult,
  onOpenLead,
}: Props) {
  const [boot, setBoot] = useState<BootstrapResponse | null>(null);
  const ready = Boolean(profile.parsed_at || profile.resume_text);

  const refresh = useCallback(async () => {
    try {
      const data = await sidecarApi.bootstrap();
      setBoot(data);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const needsYou = useMemo(
    () => (boot?.leads ?? []).filter(isApplyReady),
    [boot?.leads],
  );

  const metrics = boot?.metrics;

  return (
    <div className="animate-fade-in space-y-8">
      <header>
        <h1 className="notion-page-title">
          {ready ? `Hi${profile.name ? `, ${profile.name.split(" ")[0]}` : ""}` : "Dashboard"}
        </h1>
        <p className="mt-2 max-w-xl text-sm text-[var(--ink-muted)]">
          Paste a job URL, track what needs action, and find new matches.
        </p>
        {ready && (
          <p className="mt-1 text-xs text-[var(--ink-faint)]">
            Local profile on this machine (~/.job-intelligence-os)
          </p>
        )}
      </header>

      <section className="notion-card p-4">
        <h2 className="text-sm font-medium text-[var(--ink)]">Add a job</h2>
        <p className="mt-1 text-xs text-[var(--ink-muted)]">
          Paste any posting URL — we fetch the JD and add it to Saved.
        </p>
        <div className="mt-3">
          <PasteJobUrlBar
            onAdded={() => void refresh()}
          />
        </div>
      </section>

      {metrics && (
        <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Needs you", value: metrics.needs_you_count },
            { label: "Applied this week", value: metrics.applied_this_week },
            { label: "In interview", value: metrics.in_interview },
            { label: "Awaiting response", value: metrics.awaiting_response },
          ].map((card) => (
            <div key={card.label} className="notion-card p-4">
              <p className="text-2xl font-semibold text-[var(--ink)]">{card.value}</p>
              <p className="mt-1 text-xs text-[var(--ink-muted)]">{card.label}</p>
            </div>
          ))}
        </section>
      )}

      {needsYou.length > 0 && (
        <section>
          <h2 className="text-sm font-medium text-[var(--ink)]">Needs you</h2>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Tailored résumé ready — open and apply.
          </p>
          <ul className="mt-3 space-y-2">
            {needsYou.map((lead) => (
              <li key={lead.id}>
                <LeadCard lead={lead} onClick={() => onOpenLead?.(lead.id)} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {ready && (
        <section className="space-y-4">
          <div>
            <h2 className="text-sm font-medium text-[var(--ink)]">Find matches</h2>
            <p className="mt-1 text-xs text-[var(--ink-muted)]">
              Targeting {profile.roles?.slice(0, 2).join(", ") || "roles"} in{" "}
              {profile.locations?.join(", ") || "Remote"}.
            </p>
            <button
              type="button"
              disabled={matching}
              onClick={onFindMatches}
              className="notion-btn-primary mt-3"
            >
              {matching ? "Searching…" : "Find matching jobs"}
            </button>
            {lastResult && <p className="mt-2 text-sm text-[var(--ink-faint)]">{lastResult}</p>}
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {[
              { title: "Skills", body: profile.skills?.slice(0, 10).join(" · ") || "—" },
              {
                title: "Experience",
                body: profile.experience_bullets?.[0] || profile.summary?.slice(0, 120) || "—",
              },
              { title: "Resume", body: profile.resume_filename || "Uploaded" },
            ].map((card) => (
              <div key={card.title} className="notion-card p-4">
                <h3 className="text-sm font-medium text-[var(--ink)]">{card.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-[var(--ink-muted)]">{card.body}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
