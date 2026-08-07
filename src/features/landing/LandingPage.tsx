import { HireMELogo } from "@/components/brand/HireMELogo";
import { ScrollPipeline } from "./ScrollPipeline";

type Props = {
  onGetStarted: () => void;
  onLogin?: () => void;
};

const COMPARE = [
  { feature: "Local-first / open source", us: true, them: false },
  { feature: "Résumé tailoring per job", us: true, them: true },
  { feature: "Semantic job matching", us: true, them: true },
  { feature: "Application tracker", us: true, them: true },
  { feature: "Gmail classify + drafts", us: true, them: true },
  { feature: "You approve every submission", us: true, them: "partial" },
];

export function LandingPage({ onGetStarted, onLogin }: Props) {
  return (
    <div className="min-h-screen bg-[var(--canvas)] text-[var(--ink-secondary)]">
      <header className="sticky top-0 z-30 border-b border-[var(--hairline)]/80 bg-[var(--canvas)]/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
          <HireMELogo size="md" />
          <nav className="hidden items-center gap-8 text-sm text-[var(--ink-muted)] md:flex">
            <a href="#pipeline" className="transition-colors hover:text-[var(--ink)]">
              How it works
            </a>
            <a href="#compare" className="transition-colors hover:text-[var(--ink)]">
              Compare
            </a>
          </nav>
          <div className="flex items-center gap-2">
            {onLogin && (
              <button type="button" onClick={onLogin} className="notion-btn-ghost hidden sm:inline-flex">
                Open app
              </button>
            )}
            <button type="button" onClick={onGetStarted} className="notion-btn-primary px-4 py-2">
              Get started
            </button>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden border-b border-[var(--hairline)]">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_80%_60%_at_50%_-10%,rgba(0,117,222,0.12),transparent)]" />
        <div className="pointer-events-none absolute -right-32 top-20 h-96 w-96 rounded-full bg-[var(--primary)]/5 blur-3xl" />
        <div className="relative mx-auto max-w-6xl px-6 pb-20 pt-16 md:pb-28 md:pt-24">
          <div className="mx-auto max-w-3xl text-center">
            <p className="inline-flex items-center gap-2 rounded-full border border-[var(--hairline)] bg-white/80 px-4 py-1.5 text-xs font-medium text-[var(--ink-muted)] shadow-sm backdrop-blur">
              <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
              Open source · Runs on your machine
            </p>
            <h1 className="mt-8 font-display text-4xl font-semibold leading-[1.08] tracking-tight text-[var(--ink)] md:text-6xl">
              Your job hunt,{" "}
              <span className="bg-gradient-to-r from-[var(--primary)] to-[#6366f1] bg-clip-text text-transparent">
                under your control
              </span>
            </h1>
            <p className="mx-auto mt-6 max-w-xl text-lg leading-relaxed text-[var(--ink-muted)]">
              HireME matches roles to your résumé, tailors LaTeX per application, and tracks your pipeline —
              locally, with no cloud account.
            </p>
            <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
              <button
                type="button"
                onClick={onGetStarted}
                className="notion-btn-primary px-8 py-3 text-base shadow-lg shadow-[var(--primary)]/20"
              >
                Get started free
              </button>
              <a href="#pipeline" className="notion-btn-ghost px-8 py-3 text-base">
                Scroll the pipeline ↓
              </a>
            </div>
            <p className="mt-6 text-xs text-[var(--ink-faint)]">
              Local profile on this machine — data stays in ~/.job-intelligence-os
            </p>
          </div>

          <div className="mx-auto mt-16 max-w-4xl">
            <div className="notion-card overflow-hidden shadow-xl ring-1 ring-black/5">
              <div className="flex items-center gap-2 border-b border-[var(--hairline)] bg-[var(--canvas-soft)] px-4 py-2.5">
                <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                <span className="ml-2 text-xs text-[var(--ink-faint)]">HireME — Pipeline</span>
              </div>
              <div className="grid gap-3 p-4 sm:grid-cols-3">
                {[
                  { co: "Stripe", role: "Backend Engineer", match: 87, stage: "Saved" },
                  { co: "Notion", role: "Software Engineer", match: 72, stage: "Applied" },
                  { co: "Vercel", role: "Platform Engineer", match: 68, stage: "Interview" },
                ].map((j) => (
                  <div
                    key={j.co}
                    className="rounded-[var(--radius-sm)] border border-[var(--hairline)] bg-white p-3 transition-transform hover:-translate-y-0.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-[var(--ink)]">{j.co}</p>
                        <p className="text-xs text-[var(--ink-muted)]">{j.role}</p>
                      </div>
                      <span className="rounded-md bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold text-[var(--primary)]">
                        {j.match}%
                      </span>
                    </div>
                    <p className="mt-2 text-[10px] uppercase tracking-wide text-[var(--ink-faint)]">{j.stage}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      <ScrollPipeline />

      <section id="compare" className="border-t border-[var(--hairline)] bg-[var(--canvas-soft)] py-20">
        <div className="mx-auto max-w-3xl px-6">
          <h2 className="text-center font-display text-2xl font-semibold text-[var(--ink)]">
            HireME vs. auto-apply tools
          </h2>
          <p className="mt-2 text-center text-sm text-[var(--ink-muted)]">
            Same leverage — without surrendering your inbox or blind submissions.
          </p>
          <table className="mt-10 w-full text-sm">
            <thead>
              <tr className="border-b border-[var(--hairline)] text-left text-[var(--ink-faint)]">
                <th className="pb-3 font-medium">Feature</th>
                <th className="pb-3 font-medium">HireME</th>
                <th className="pb-3 font-medium">Tsenta / JobAssist</th>
              </tr>
            </thead>
            <tbody>
              {COMPARE.map((row) => (
                <tr key={row.feature} className="border-b border-[var(--hairline)]">
                  <td className="py-3 text-[var(--ink-secondary)]">{row.feature}</td>
                  <td className="py-3">{row.us === true ? "✓" : row.us === false ? "—" : row.us}</td>
                  <td className="py-3">{row.them === true ? "✓" : row.them === false ? "—" : row.them}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="border-t border-[var(--hairline)] py-24 text-center">
        <HireMELogo size="lg" className="justify-center" />
        <h2 className="mt-6 font-display text-3xl font-semibold text-[var(--ink)]">Ready to hunt on your terms?</h2>
        <p className="mt-3 text-[var(--ink-muted)]">Upload your résumé. Find matches in minutes.</p>
        <button type="button" onClick={onGetStarted} className="notion-btn-primary mt-8 px-10 py-3 text-base">
          Get started
        </button>
      </section>

      <footer className="border-t border-[var(--hairline)] py-8 text-center text-xs text-[var(--ink-faint)]">
        HireME — local-first · open source
      </footer>
    </div>
  );
}
