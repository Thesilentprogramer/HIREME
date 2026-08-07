import { useCallback, useEffect, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { AppSettings, CareersBoard, DoctorChannel, SchedulerSettings } from "@/lib/api/types";
import { NATIVE_PLATFORM_OPTIONS, WEB_PLATFORM_OPTIONS } from "@/lib/platformLabels";

const INTERVALS = [6, 12, 24] as const;
const EMAIL_INTERVALS = [5, 15, 30, 60] as const;
const LLM_PROVIDERS = ["nvidia", "openai", "noop"] as const;

type Props = {
  onEditProfile: () => void;
};

export function SettingsView({ onEditProfile }: Props) {
  const [scheduler, setScheduler] = useState<SchedulerSettings | null>(null);
  const [appSettings, setAppSettings] = useState<AppSettings | null>(null);
  const [doctorChannels, setDoctorChannels] = useState<DoctorChannel[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const [exaKey, setExaKey] = useState("");
  const [jinaKey, setJinaKey] = useState("");
  const [nvidiaKey, setNvidiaKey] = useState("");
  const [openaiKey, setOpenaiKey] = useState("");
  const [boardToken, setBoardToken] = useState("");
  const [boardLabel, setBoardLabel] = useState("");
  const [boardsBusy, setBoardsBusy] = useState(false);
  const [boardsResult, setBoardsResult] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const boot = await sidecarApi.bootstrap();
      if (boot.scheduler) setScheduler(boot.scheduler);
    } catch (err) {
      setError(
        err instanceof Error && err.message.includes("404")
          ? "Sidecar not reachable or out of date — restart: uv run python -m backend.main"
          : err instanceof Error
            ? err.message
            : String(err),
      );
      return;
    }

    const failures: string[] = [];
    try {
      const sched = await sidecarApi.getSchedulerSettings();
      setScheduler(sched);
    } catch {
      failures.push("scheduler");
    }

    try {
      const app = await sidecarApi.getAppSettings();
      setAppSettings(app);
    } catch {
      failures.push("app settings");
    }

    try {
      const doctor = await sidecarApi.onboardingDoctor();
      setDoctorChannels(doctor.channels ?? []);
    } catch {
      failures.push("doctor");
    }

    if (failures.length > 0) {
      setError(
        `Sidecar missing endpoints (${failures.join(", ")}). Restart the sidecar: uv run python -m backend.main`,
      );
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function flashSaved() {
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2000);
  }

  async function patchScheduler(partial: {
    match_enabled?: boolean;
    match_interval_hours?: number;
    email_poll_enabled?: boolean;
    email_poll_interval_minutes?: number;
    boards_enabled?: boolean;
    boards_interval_hours?: number;
  }) {
    setBusy(true);
    setError(null);
    try {
      const updated = await sidecarApi.patchSchedulerSettings(partial);
      setScheduler(updated);
      flashSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function addBoard() {
    if (!appSettings || !boardToken.trim()) return;
    const next: CareersBoard[] = [
      ...(appSettings.careers_boards ?? []),
      {
        vendor: "greenhouse",
        token: boardToken.trim(),
        label: boardLabel.trim() || boardToken.trim(),
      },
    ];
    await patchApp({ careers_boards: next });
    setBoardToken("");
    setBoardLabel("");
  }

  async function removeBoard(token: string) {
    if (!appSettings) return;
    const next = (appSettings.careers_boards ?? []).filter((b) => b.token !== token);
    await patchApp({ careers_boards: next });
  }

  async function pollBoards() {
    setBoardsBusy(true);
    setBoardsResult(null);
    setError(null);
    try {
      const res = await sidecarApi.boardsScrape();
      setBoardsResult(
        `Accepted ${res.accepted} · rejected ${res.rejected} · duplicates ${res.duplicates}` +
          (res.boards_polled != null ? ` · boards ${res.boards_polled}` : ""),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBoardsBusy(false);
    }
  }

  async function patchApp(partial: Partial<AppSettings>) {
    setBusy(true);
    setError(null);
    try {
      const updated = await sidecarApi.patchAppSettings(partial);
      setAppSettings(updated);
      flashSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function saveApiKeys() {
    const partial: Partial<AppSettings> = {};
    if (exaKey) partial.exa_api_key = exaKey;
    if (jinaKey) partial.jina_api_key = jinaKey;
    if (nvidiaKey) partial.nvidia_api_key = nvidiaKey;
    if (openaiKey) partial.openai_api_key = openaiKey;
    if (Object.keys(partial).length === 0) return;
    await patchApp(partial);
    setExaKey("");
    setJinaKey("");
    setNvidiaKey("");
    setOpenaiKey("");
  }

  function channelHealthy(name: string): boolean {
    return doctorChannels.some(
      (c) => (c.name === name || (name === "twitter" && c.name === "x")) && c.healthy,
    );
  }

  const last = scheduler?.last_match_result;
  const webPlatforms = appSettings?.web_platforms ?? {};

  return (
    <div className="animate-fade-in mx-auto max-w-lg space-y-8">
      <header>
        <h1 className="notion-page-title">Setup</h1>
        <p className="mt-2 text-sm text-[var(--ink-muted)]">
          API keys, job sources, and automation. Settings override .env when saved here.
        </p>
      </header>

      <section className="notion-card space-y-4 p-6">
        <h2 className="text-sm font-medium text-[var(--ink)]">API keys</h2>
        <p className="text-xs text-[var(--ink-muted)]">
          Stored locally in ~/.job-intelligence-os/app_settings.json
        </p>
        {appSettings && (
          <div className="space-y-3 text-sm">
            <label className="block">
              <span className="text-xs text-[var(--ink-muted)]">Exa API key</span>
              <input
                type="password"
                value={exaKey}
                onChange={(e) => setExaKey(e.target.value)}
                placeholder={appSettings.exa_api_key_configured ? "•••• configured" : "Paste key"}
                className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[var(--ink-muted)]">Jina API key</span>
              <input
                type="password"
                value={jinaKey}
                onChange={(e) => setJinaKey(e.target.value)}
                placeholder={appSettings.jina_api_key_configured ? "•••• configured" : "Paste key"}
                className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[var(--ink-muted)]">NVIDIA API key</span>
              <input
                type="password"
                value={nvidiaKey}
                onChange={(e) => setNvidiaKey(e.target.value)}
                placeholder={appSettings.nvidia_api_key_configured ? "•••• configured" : "Paste key"}
                className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[var(--ink-muted)]">OpenAI API key</span>
              <input
                type="password"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder={appSettings.openai_api_key_configured ? "•••• configured" : "Paste key"}
                className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              />
            </label>
            <button type="button" disabled={busy} onClick={() => void saveApiKeys()} className="notion-btn-primary">
              Save API keys
            </button>
          </div>
        )}
      </section>

      {appSettings && (
        <section className="notion-card space-y-4 p-6">
          <h2 className="text-sm font-medium text-[var(--ink)]">LLM</h2>
          <label className="block text-sm">
            <span className="text-[var(--ink-muted)]">Provider</span>
            <select
              value={appSettings.llm_provider || "nvidia"}
              disabled={busy}
              onChange={(e) => void patchApp({ llm_provider: e.target.value })}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
            >
              {LLM_PROVIDERS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="text-[var(--ink-muted)]">Model</span>
            <input
              value={appSettings.llm_model}
              disabled={busy}
              onChange={(e) => setAppSettings({ ...appSettings, llm_model: e.target.value })}
              onBlur={() => void patchApp({ llm_model: appSettings.llm_model })}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
            />
          </label>
        </section>
      )}

      {appSettings && (
        <section className="notion-card space-y-4 p-6">
          <h2 className="text-sm font-medium text-[var(--ink)]">Job sources</h2>
          <p className="text-xs text-[var(--ink-muted)]">
            Web boards use Exa/Jina. LinkedIn, X, and Reddit use native Agent-Reach (requires cookies).
          </p>

          <div>
            <p className="text-xs font-medium text-[var(--ink-muted)]">Web boards</p>
            <div className="mt-2 space-y-2">
              {WEB_PLATFORM_OPTIONS.map((p) => (
                <label key={p.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={webPlatforms[p.id] ?? true}
                    disabled={busy}
                    onChange={(e) => {
                      const next = { ...webPlatforms, [p.id]: e.target.checked };
                      setAppSettings({ ...appSettings, web_platforms: next });
                      void patchApp({ web_platforms: next });
                    }}
                  />
                  {p.label}
                </label>
              ))}
            </div>
          </div>

          <div>
            <p className="text-xs font-medium text-[var(--ink-muted)]">Native platforms</p>
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={appSettings.allow_keychain_platforms ?? false}
                disabled={busy}
                onChange={(e) => void patchApp({ allow_keychain_platforms: e.target.checked })}
              />
              Allow Chrome keychain access (macOS — click Always Allow)
            </label>
            <div className="mt-2 space-y-2">
              {NATIVE_PLATFORM_OPTIONS.map((p) => {
                const enabledKey = (
                  p.id === "linkedin"
                    ? ("linkedin_enabled" as const)
                    : p.id === "twitter"
                      ? ("twitter_enabled" as const)
                      : ("reddit_enabled" as const)
                );
                const healthy = channelHealthy(p.id);
                return (
                  <label key={p.id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={appSettings[enabledKey]}
                      disabled={busy || !healthy || !appSettings.allow_keychain_platforms}
                      onChange={(e) => void patchApp({ [enabledKey]: e.target.checked })}
                    />
                    <span>
                      {p.label}
                      <span
                        className={`ml-2 text-[10px] ${healthy ? "text-emerald-600" : "text-[var(--ink-faint)]"}`}
                      >
                        {healthy ? "ready" : "needs auth"}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
            <p className="mt-2 text-xs text-[var(--ink-faint)]">
              Run <code className="rounded bg-[var(--canvas-soft)] px-1">agent-reach install</code> and
              configure cookies in ~/.agent-reach/config.yaml
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void sidecarApi.onboardingDoctor().then((d) => setDoctorChannels(d.channels ?? []))
              }
              className="notion-btn-ghost mt-2 text-xs"
            >
              Refresh channel status
            </button>
          </div>

          {appSettings.enabled_platforms && (
            <p className="text-xs text-[var(--ink-faint)]">
              Active for match: {appSettings.enabled_platforms.join(", ") || "none"}
            </p>
          )}
        </section>
      )}

      {appSettings && (
        <section className="notion-card space-y-4 p-6">
          <h2 className="text-sm font-medium text-[var(--ink)]">Target companies (Greenhouse)</h2>
          <p className="text-xs text-[var(--ink-muted)]">
            Add board tokens from <code className="rounded bg-[var(--canvas-soft)] px-1">boards.greenhouse.io/&#123;token&#125;</code>
          </p>
          <ul className="space-y-2">
            {(appSettings.careers_boards ?? []).map((b) => (
              <li
                key={b.token}
                className="flex items-center justify-between rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              >
                <span>
                  {b.label}{" "}
                  <span className="text-xs text-[var(--ink-faint)]">({b.token})</span>
                </span>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void removeBoard(b.token)}
                  className="text-xs text-[var(--ink-muted)] hover:underline"
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            <input
              value={boardToken}
              onChange={(e) => setBoardToken(e.target.value)}
              placeholder="Board token (e.g. stripe)"
              className="min-w-[8rem] flex-1 rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
            />
            <input
              value={boardLabel}
              onChange={(e) => setBoardLabel(e.target.value)}
              placeholder="Label"
              className="min-w-[6rem] flex-1 rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
            />
            <button type="button" disabled={busy || !boardToken.trim()} onClick={() => void addBoard()} className="notion-btn-ghost text-xs">
              Add
            </button>
          </div>
          <button
            type="button"
            disabled={boardsBusy || !(appSettings.careers_boards ?? []).length}
            onClick={() => void pollBoards()}
            className="notion-btn-primary text-xs"
          >
            {boardsBusy ? "Polling…" : "Poll boards now"}
          </button>
          {boardsResult && <p className="text-xs text-[var(--ink-muted)]">{boardsResult}</p>}
          {scheduler && (
            <label className="flex items-center gap-2 text-sm text-[var(--ink-secondary)]">
              <input
                type="checkbox"
                checked={scheduler.boards_enabled ?? false}
                disabled={busy}
                onChange={(e) => void patchScheduler({ boards_enabled: e.target.checked })}
              />
              Schedule board polls every{" "}
              <select
                value={scheduler.boards_interval_hours ?? 12}
                disabled={busy || !scheduler.boards_enabled}
                onChange={(e) =>
                  void patchScheduler({ boards_interval_hours: Number(e.target.value) })
                }
                className="rounded border border-[var(--hairline)] px-1 py-0.5 text-xs"
              >
                {INTERVALS.map((h) => (
                  <option key={h} value={h}>
                    {h}h
                  </option>
                ))}
              </select>
            </label>
          )}
        </section>
      )}

      {appSettings && (
        <section className="notion-card space-y-3 p-6">
          <h2 className="text-sm font-medium text-[var(--ink)]">Blocked companies</h2>
          <textarea
            value={appSettings.blocked_companies}
            disabled={busy}
            onChange={(e) => setAppSettings({ ...appSettings, blocked_companies: e.target.value })}
            onBlur={() => void patchApp({ blocked_companies: appSettings.blocked_companies })}
            rows={3}
            placeholder="Acme Corp, BadCo"
            className="w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
          />
        </section>
      )}

      <section className="notion-card space-y-4 p-6">
        <h2 className="text-sm font-medium text-[var(--ink)]">Auto-find matches</h2>
        {scheduler && (
          <>
            <label className="flex items-center gap-2 text-sm text-[var(--ink-secondary)]">
              <input
                type="checkbox"
                checked={scheduler.match_enabled}
                disabled={busy}
                onChange={(e) => void patchScheduler({ match_enabled: e.target.checked })}
              />
              Enable scheduled matching
            </label>
            <label className="block text-sm">
              <span className="text-[var(--ink-muted)]">Interval</span>
              <select
                value={scheduler.match_interval_hours}
                disabled={busy || !scheduler.match_enabled}
                onChange={(e) =>
                  void patchScheduler({ match_interval_hours: Number(e.target.value) })
                }
                className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2 text-sm"
              >
                {INTERVALS.map((h) => (
                  <option key={h} value={h}>
                    Every {h} hours
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2 text-sm text-[var(--ink-secondary)]">
              <input
                type="checkbox"
                checked={scheduler.email_poll_enabled ?? false}
                disabled={busy}
                onChange={(e) => void patchScheduler({ email_poll_enabled: e.target.checked })}
              />
              Schedule Gmail poll every{" "}
              <select
                value={scheduler.email_poll_interval_minutes ?? 15}
                disabled={busy || !scheduler.email_poll_enabled}
                onChange={(e) =>
                  void patchScheduler({ email_poll_interval_minutes: Number(e.target.value) })
                }
                className="rounded border border-[var(--hairline)] px-1 py-0.5 text-xs"
              >
                {EMAIL_INTERVALS.map((m) => (
                  <option key={m} value={m}>
                    {m}m
                  </option>
                ))}
              </select>
            </label>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs text-[var(--ink-secondary)]">
              <dt className="text-[var(--ink-faint)]">Last run</dt>
              <dd>
                {scheduler.last_match_run_at
                  ? new Date(scheduler.last_match_run_at).toLocaleString()
                  : "Never"}
              </dd>
              {last && (
                <>
                  <dt className="text-[var(--ink-faint)]">Last result</dt>
                  <dd>
                    {last.error
                      ? last.error
                      : `Matched ${last.accepted ?? 0} · rejected ${last.rejected ?? 0}`}
                  </dd>
                </>
              )}
            </dl>
          </>
        )}
      </section>

      <section className="notion-card p-6">
        <h2 className="text-sm font-medium text-[var(--ink)]">Profile</h2>
        <p className="mt-1 text-xs text-[var(--ink-muted)]">
          Update résumé, roles, locations, and Gmail connection.
        </p>
        <button type="button" onClick={onEditProfile} className="notion-btn-primary mt-4">
          Edit profile
        </button>
      </section>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {saved && <p className="text-sm text-emerald-700">Saved</p>}
    </div>
  );
}
