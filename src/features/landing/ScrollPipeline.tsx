import { useEffect, useRef, useState } from "react";

const SCENES = [
  {
    id: "find",
    step: "01",
    title: "Find",
    headline: "Semantic match across boards",
    body: "Wellfound, Indeed, India boards — ranked by résumé fit, not keyword spam.",
    color: "#6366f1",
    svg: (
      <svg viewBox="0 0 200 140" className="h-full w-full" aria-hidden>
        <rect x="20" y="30" width="160" height="80" rx="8" fill="#eef2ff" stroke="#6366f1" strokeWidth="2" />
        <circle cx="50" cy="55" r="12" fill="#6366f1" opacity="0.3" />
        <rect x="70" y="48" width="90" height="8" rx="4" fill="#6366f1" opacity="0.5" />
        <rect x="70" y="62" width="60" height="6" rx="3" fill="#a5b4fc" />
        <rect x="35" y="88" width="45" height="14" rx="4" fill="#6366f1" />
        <text x="42" y="99" fill="white" fontSize="8" fontWeight="600">
          87%
        </text>
      </svg>
    ),
  },
  {
    id: "prep",
    step: "02",
    title: "Prep",
    headline: "LaTeX tailor per role",
    body: "Drafter → reviewer → your approval. Every PDF is JD-aligned and honest.",
    color: "#8b5cf6",
    svg: (
      <svg viewBox="0 0 200 140" className="h-full w-full" aria-hidden>
        <rect x="55" y="20" width="90" height="100" rx="4" fill="white" stroke="#8b5cf6" strokeWidth="2" />
        <rect x="65" y="32" width="50" height="4" rx="2" fill="#8b5cf6" opacity="0.6" />
        <rect x="65" y="42" width="70" height="3" rx="1.5" fill="#ddd6fe" />
        <rect x="65" y="50" width="65" height="3" rx="1.5" fill="#ddd6fe" />
        <rect x="65" y="58" width="70" height="3" rx="1.5" fill="#ddd6fe" />
        <rect x="65" y="72" width="40" height="3" rx="1.5" fill="#c4b5fd" />
        <rect x="65" y="80" width="55" height="3" rx="1.5" fill="#c4b5fd" />
        <path d="M130 95 L145 110 L165 85" stroke="#10b981" strokeWidth="3" fill="none" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    id: "apply",
    step: "03",
    title: "Apply",
    headline: "You stay in control",
    body: "Open apply URL, download tailored PDF, confirm with a receipt. No silent submits.",
    color: "#10b981",
    svg: (
      <svg viewBox="0 0 200 140" className="h-full w-full" aria-hidden>
        <rect x="30" y="40" width="140" height="60" rx="8" fill="#ecfdf5" stroke="#10b981" strokeWidth="2" />
        <rect x="45" y="55" width="50" height="30" rx="4" fill="white" stroke="#10b981" strokeWidth="1.5" />
        <path d="M55 70 L62 77 L75 63" stroke="#10b981" strokeWidth="2" fill="none" />
        <rect x="105" y="58" width="50" height="10" rx="5" fill="#10b981" />
        <text x="115" y="66" fill="white" fontSize="7" fontWeight="600">
          Apply
        </text>
      </svg>
    ),
  },
  {
    id: "track",
    step: "04",
    title: "Track",
    headline: "Pipeline + Gmail",
    body: "Kanban stages, recruiter reply classification, follow-up drafts — one workbench.",
    color: "#0075de",
    svg: (
      <svg viewBox="0 0 200 140" className="h-full w-full" aria-hidden>
        {[0, 1, 2, 3].map((col) => (
          <g key={col}>
            <rect
              x={25 + col * 40}
              y={25}
              width="32"
              height="90"
              rx="4"
              fill="#f0f9ff"
              stroke="#0075de"
              strokeWidth="1"
              opacity={0.4 + col * 0.15}
            />
            <rect x={28 + col * 40} y={35 + col * 8} width="26" height="18" rx="3" fill="white" stroke="#0075de" strokeWidth="1" />
          </g>
        ))}
      </svg>
    ),
  },
];

export function ScrollPipeline() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    function onScroll() {
      const rect = el!.getBoundingClientRect();
      const viewH = window.innerHeight;
      const scrollable = el!.offsetHeight - viewH;
      if (scrollable <= 0) return;
      const scrolled = Math.min(Math.max(-rect.top, 0), scrollable);
      const progress = scrolled / scrollable;
      const idx = Math.min(SCENES.length - 1, Math.floor(progress * SCENES.length));
      setActive(idx);
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const scene = SCENES[active];

  return (
    <section id="pipeline" className="relative border-t border-[var(--hairline)] bg-[var(--canvas)]">
      <div ref={containerRef} className="relative" style={{ height: `${SCENES.length * 100}vh` }}>
        <div className="sticky top-0 flex h-screen items-center">
          <div className="mx-auto grid w-full max-w-6xl gap-12 px-6 md:grid-cols-2 md:items-center">
            <div className="space-y-6">
              <p className="text-xs font-semibold uppercase tracking-widest text-[var(--ink-faint)]">
                Scroll the journey
              </p>
              <div className="flex gap-2">
                {SCENES.map((s, i) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      const el = containerRef.current;
                      if (!el) return;
                      const top = el.offsetTop + (i / SCENES.length) * (el.offsetHeight - window.innerHeight);
                      window.scrollTo({ top, behavior: "smooth" });
                    }}
                    className="h-1.5 flex-1 rounded-full transition-colors"
                    style={{ backgroundColor: i <= active ? s.color : "var(--hairline)" }}
                    aria-label={`Go to ${s.title}`}
                  />
                ))}
              </div>
              <div className="transition-all duration-500">
                <p className="text-sm font-medium" style={{ color: scene.color }}>
                  {scene.step} · {scene.title}
                </p>
                <h2 className="mt-2 font-display text-3xl font-semibold text-[var(--ink)] md:text-4xl">
                  {scene.headline}
                </h2>
                <p className="mt-4 max-w-md text-base leading-relaxed text-[var(--ink-muted)]">{scene.body}</p>
              </div>
            </div>

            <div
              className="relative aspect-[4/3] overflow-hidden rounded-2xl border border-[var(--hairline)] bg-gradient-to-br from-white to-[var(--canvas-soft)] p-8 shadow-lg transition-all duration-700"
              style={{ boxShadow: `0 24px 48px -12px ${scene.color}33` }}
            >
              <div className="absolute inset-0 opacity-20" style={{ background: `radial-gradient(circle at 30% 30%, ${scene.color}, transparent 70%)` }} />
              <div className="relative h-full w-full">{SCENES[active].svg}</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
