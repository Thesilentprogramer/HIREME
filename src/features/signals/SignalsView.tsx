import { useCallback, useEffect, useMemo, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { FeedPost } from "@/lib/api/types";

type Props = {
  onOpenLead?: (leadId: string) => void;
};

const PLATFORM_LABELS: Record<string, string> = {
  linkedin: "LinkedIn",
  twitter: "X",
  reddit: "Reddit",
};

function relativeTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return iso;
  const mins = Math.round((Date.now() - t) / 60000);
  if (mins < 60) return `${Math.max(mins, 0)}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export function SignalsView({ onOpenLead }: Props) {
  const [posts, setPosts] = useState<FeedPost[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [platformFilter, setPlatformFilter] = useState<string>("all");
  const [refreshMeta, setRefreshMeta] = useState<string | null>(null);

  const loadCached = useCallback(async () => {
    const res = await sidecarApi.listSignals();
    setPosts(res.posts);
  }, []);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    setError(null);
    try {
      const result = await sidecarApi.refreshSignals();
      if (result.error) setRefreshMeta(result.error);
      else {
        const paused = (result.paused ?? [])
          .map((p) => {
            const label = PLATFORM_LABELS[p.platform] ?? p.platform;
            const until = Date.parse(p.until);
            if (Number.isNaN(until)) return `${label} paused`;
            const mins = Math.max(1, Math.round((until - Date.now()) / 60000));
            return `${label} paused ${mins}m`;
          })
          .join(" · ");
        const twSources = result.twitter_sources ?? [];
        const liSources = result.linkedin_sources ?? [];
        const feedBits = (label: string, handle: string | null | undefined, sources: string[], kept?: number) => {
          if (!handle && !sources.length) return null;
          return [
            handle ? `${label} @${handle}` : label,
            typeof kept === "number" ? `timeline ${kept} kept` : null,
            sources.includes("search")
              ? "search backfill on"
              : sources.includes("timeline")
                ? "search backfill off"
                : null,
          ]
            .filter(Boolean)
            .join(" · ");
        };
        const xBits = feedBits("X", result.x_handle, twSources, result.twitter_timeline_kept);
        const liBits = feedBits(
          "LinkedIn",
          result.linkedin_handle,
          liSources,
          result.linkedin_timeline_kept,
        );
        const parts = [
          result.role_used ? `Role: ${result.role_used}` : null,
          xBits,
          liBits,
          `Fetched ${result.fetched}`,
          `${result.new_count} new`,
          typeof result.stale_dismissed === "number"
            ? `${result.stale_dismissed} stale dismissed`
            : null,
          (result.platforms_searched ?? []).length
            ? (result.platforms_searched ?? []).map((p) => PLATFORM_LABELS[p] ?? p).join(", ")
            : "none",
          paused || null,
          (result.errors ?? []).length ? result.errors?.[0] : null,
        ].filter(Boolean);
        setRefreshMeta(parts.join(" · "));
      }
      await loadCached();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRefreshing(false);
    }
  }, [loadCached]);

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      setLoading(true);
      try {
        await loadCached();
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
      if (!cancelled) void refresh();
    }
    void boot();
    return () => {
      cancelled = true;
    };
  }, [loadCached, refresh]);

  const filtered = useMemo(() => {
    if (platformFilter === "all") return posts;
    return posts.filter((p) => p.source_platform === platformFilter);
  }, [posts, platformFilter]);

  async function dismiss(post: FeedPost) {
    setBusyId(post.id);
    setError(null);
    try {
      await sidecarApi.dismissSignal(post.id);
      setPosts((prev) => prev.filter((p) => p.id !== post.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  async function save(post: FeedPost) {
    setBusyId(post.id);
    setError(null);
    try {
      const res = await sidecarApi.saveSignal(post.id);
      setPosts((prev) =>
        prev.map((p) => (p.id === post.id ? { ...p, ...res.post, lead_id: res.lead_id } : p)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  function apply(post: FeedPost) {
    window.open(post.source_url, "_blank", "noopener,noreferrer");
  }

  return (
    <div className="animate-fade-in space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="notion-page-title">Signals</h1>
          <p className="mt-2 max-w-xl text-sm text-[var(--ink-muted)]">
            Hiring posts from LinkedIn, X, and Reddit. Apply opens the post; Save adds it to your
            pipeline.
          </p>
          {refreshMeta && (
            <p className="mt-1 text-xs text-[var(--ink-faint)]">{refreshMeta}</p>
          )}
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={refreshing}
          className="notion-btn-ghost text-xs"
        >
          {refreshing ? "Refreshing…" : "Refresh"}
        </button>
      </header>

      <div className="flex flex-wrap gap-1">
        {["all", "linkedin", "twitter", "reddit"].map((id) => (
          <button
            key={id}
            type="button"
            onClick={() => setPlatformFilter(id)}
            className={`rounded-[var(--radius-sm)] px-2.5 py-1 text-xs ${
              platformFilter === id
                ? "bg-[var(--sidebar-active)] font-medium text-[var(--ink)]"
                : "text-[var(--ink-muted)] hover:bg-[var(--canvas-soft)]"
            }`}
          >
            {id === "all" ? "All" : PLATFORM_LABELS[id] ?? id}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm text-[var(--ink-muted)]">Loading…</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}

      {!loading && filtered.length === 0 && (
        <div className="notion-card px-6 py-10 text-center">
          <p className="text-sm text-[var(--ink-muted)]">No signals yet.</p>
          <p className="mt-2 text-xs text-[var(--ink-faint)]">
            Enable LinkedIn, X, or Reddit in Setup, then hit Refresh.
          </p>
        </div>
      )}

      <div className="space-y-3">
        {filtered.map((post) => (
          <article key={post.id} className="notion-card p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--ink-faint)]">
                  <span className="rounded bg-[var(--canvas-soft)] px-1.5 py-0.5 font-medium text-[var(--ink-muted)]">
                    {PLATFORM_LABELS[post.source_platform] ?? post.source_platform}
                  </span>
                  {post.author && <span>{post.author}</span>}
                  <span>{relativeTime(post.posted_at ?? post.fetched_at)}</span>
                  {post.lead_id && (
                    <span className="text-[var(--primary)]">In pipeline</span>
                  )}
                </div>
                <h2 className="mt-2 text-sm font-medium text-[var(--ink)]">
                  {post.title || post.role_guess || "Hiring post"}
                </h2>
                {(post.company_guess || post.role_guess) && (
                  <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
                    {[post.company_guess, post.role_guess].filter(Boolean).join(" · ")}
                  </p>
                )}
                {post.snippet && (
                  <p className="mt-2 line-clamp-4 text-xs text-[var(--ink-secondary)]">
                    {post.snippet}
                  </p>
                )}
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => apply(post)}
                className="notion-btn-primary text-xs"
              >
                Apply
              </button>
              {post.lead_id ? (
                <button
                  type="button"
                  onClick={() => onOpenLead?.(post.lead_id!)}
                  className="notion-btn-ghost text-xs"
                >
                  Open lead
                </button>
              ) : (
                <button
                  type="button"
                  disabled={busyId === post.id}
                  onClick={() => void save(post)}
                  className="notion-btn-ghost text-xs"
                >
                  Save to pipeline
                </button>
              )}
              <button
                type="button"
                disabled={busyId === post.id}
                onClick={() => void dismiss(post)}
                className="notion-btn-ghost text-xs text-[var(--ink-faint)]"
              >
                Dismiss
              </button>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
