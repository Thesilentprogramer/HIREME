import { useRef, useState } from "react";
import { sidecarApi } from "@/lib/api/client";
import type { DoctorChannel, OnboardingState, UserProfile } from "@/lib/api/types";
import { NATIVE_PLATFORM_OPTIONS } from "@/lib/platformLabels";

type Step = "welcome" | "resume" | "preferences" | "email" | "sources" | "ready";

const STEPS: Step[] = ["welcome", "resume", "preferences", "email", "sources", "ready"];

type Props = {
  initial: OnboardingState;
  initialProfile: UserProfile;
  onComplete: (state: OnboardingState, profile: UserProfile) => void;
  onBack?: () => void;
};

export function OnboardingWizard({ initialProfile, onComplete, onBack }: Props) {
  const [step, setStep] = useState<Step>(initialProfile.parsed_at ? "preferences" : "welcome");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [profile, setProfile] = useState<UserProfile>(initialProfile);
  const [locations, setLocations] = useState(profile.locations.join(", ") || "Remote");
  const [roles, setRoles] = useState(profile.roles.join(", ") || "Software Engineer");
  const [remoteOnly, setRemoteOnly] = useState(profile.locations.includes("Remote"));
  const [doctorChannels, setDoctorChannels] = useState<DoctorChannel[]>([]);
  const [installMsg, setInstallMsg] = useState<string | null>(null);
  const [allowKeychain, setAllowKeychain] = useState(false);
  const [nativeEnabled, setNativeEnabled] = useState<Record<string, boolean>>({
    linkedin: false,
    twitter: false,
    reddit: false,
  });
  const fileRef = useRef<HTMLInputElement>(null);

  const stepIndex = STEPS.indexOf(step);

  async function handleUpload(file: File) {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.uploadResume(file);
      setProfile(res.profile);
      setLocations(res.profile.locations?.join(", ") || "Remote");
      setRoles(res.profile.roles?.join(", ") || "Software Engineer");
      setStep("preferences");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function savePreferences() {
    setProfile((p) => ({
      ...p,
      locations: locations.split(",").map((s) => s.trim()).filter(Boolean),
      roles: roles.split(",").map((s) => s.trim()).filter(Boolean),
    }));
    setStep("email");
  }

  async function runDoctor() {
    setBusy(true);
    setError(null);
    try {
      const doctor = await sidecarApi.onboardingDoctor();
      setDoctorChannels(doctor.channels ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function runInstall() {
    setBusy(true);
    setError(null);
    try {
      const res = await sidecarApi.onboardingInstall();
      setInstallMsg(res.message ?? (res.ok ? "Installed" : "Install finished with warnings"));
      await runDoctor();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  function channelHealthy(name: string): boolean {
    return doctorChannels.some(
      (c) => (c.name === name || (name === "twitter" && c.name === "x")) && c.healthy,
    );
  }

  async function finish(skipEmail: boolean) {
    if (step === "email") {
      setStep("sources");
      void runDoctor();
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const updated: UserProfile = {
        ...profile,
        locations: remoteOnly
          ? [...new Set([...locations.split(",").map((s) => s.trim()).filter(Boolean), "Remote"])]
          : locations.split(",").map((s) => s.trim()).filter(Boolean),
        roles: roles.split(",").map((s) => s.trim()).filter(Boolean),
      };
      await sidecarApi.patchProfile({
        locations: updated.locations,
        roles: updated.roles,
      });

      const platformsReady = NATIVE_PLATFORM_OPTIONS.filter((p) => nativeEnabled[p.id]).map(
        (p) => p.id,
      );

      await sidecarApi.patchAppSettings({
        allow_keychain_platforms: allowKeychain,
        linkedin_enabled: nativeEnabled.linkedin,
        twitter_enabled: nativeEnabled.twitter,
        reddit_enabled: nativeEnabled.reddit,
      });

      const state = await sidecarApi.onboardingComplete({
        platforms_ready: platformsReady,
        skipped_auth: NATIVE_PLATFORM_OPTIONS.filter((p) => !nativeEnabled[p.id]).map((p) => p.id),
      });
      onComplete(state, updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
    if (skipEmail) return;
  }

  function connectGmail() {
    window.open(sidecarApi.gmailAuthStartUrl(), "_blank");
  }

  return (
    <div className="mx-auto min-h-screen max-w-lg animate-fade-in px-6 py-10">
      {onBack && (
        <button type="button" onClick={onBack} className="notion-btn-ghost mb-6 text-xs">
          ← Back
        </button>
      )}

      <div className="mb-8 flex gap-1">
        {STEPS.map((s, i) => (
          <div
            key={s}
            className={`h-1 flex-1 rounded-full ${i <= stepIndex ? "bg-[var(--primary)]" : "bg-[var(--hairline)]"}`}
          />
        ))}
      </div>

      {error && (
        <div className="mb-4 notion-card border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {step === "welcome" && (
        <section className="space-y-6">
          <h1 className="notion-page-title">Let&apos;s set up your hunt</h1>
          <p className="text-sm text-[var(--ink-muted)]">
            Local profile on this machine — no cloud account. Upload résumé, set preferences,
            connect job sources.
          </p>
          <ul className="space-y-3 text-sm text-[var(--ink-secondary)]">
            <li className="flex gap-2">
              <span className="text-[var(--primary)]">1.</span> Upload résumé (PDF or DOCX)
            </li>
            <li className="flex gap-2">
              <span className="text-[var(--primary)]">2.</span> Target roles & locations
            </li>
            <li className="flex gap-2">
              <span className="text-[var(--primary)]">3.</span> Gmail + LinkedIn/X/Reddit (optional)
            </li>
          </ul>
          <button type="button" onClick={() => setStep("resume")} className="notion-btn-primary w-full py-2.5">
            Continue
          </button>
        </section>
      )}

      {step === "resume" && (
        <section className="notion-card space-y-5 p-6">
          <h2 className="font-display text-xl text-[var(--ink)]">Upload your résumé</h2>
          <p className="text-sm text-[var(--ink-muted)]">
            We parse skills, roles, and experience to power semantic job matching.
          </p>
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleUpload(f);
            }}
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => fileRef.current?.click()}
            className="notion-btn-primary w-full py-2.5"
          >
            {busy ? "Parsing…" : "Choose file"}
          </button>
          {profile.parsed_at && (
            <p className="text-xs text-emerald-600">Parsed: {profile.name || "Profile ready"}</p>
          )}
        </section>
      )}

      {step === "preferences" && (
        <section className="notion-card space-y-5 p-6">
          <h2 className="font-display text-xl text-[var(--ink)]">Job preferences</h2>
          <label className="block text-sm">
            <span className="text-[var(--ink-muted)]">Target roles</span>
            <input
              value={roles}
              onChange={(e) => setRoles(e.target.value)}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2"
              placeholder="Software Engineer, Backend Engineer"
            />
          </label>
          <label className="block text-sm">
            <span className="text-[var(--ink-muted)]">Locations</span>
            <input
              value={locations}
              onChange={(e) => setLocations(e.target.value)}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-2"
              placeholder="Bangalore, Remote"
            />
          </label>
          <label className="flex items-center gap-2 text-sm text-[var(--ink-secondary)]">
            <input type="checkbox" checked={remoteOnly} onChange={(e) => setRemoteOnly(e.target.checked)} />
            Remote-friendly only
          </label>
          <button type="button" onClick={() => void savePreferences()} className="notion-btn-primary w-full py-2.5">
            Continue
          </button>
        </section>
      )}

      {step === "email" && (
        <section className="notion-card space-y-5 p-6">
          <h2 className="font-display text-xl text-[var(--ink)]">Connect Gmail</h2>
          <p className="text-sm text-[var(--ink-muted)]">
            Optional — classify recruiter replies and auto-update your pipeline.
          </p>
          <button type="button" onClick={connectGmail} className="notion-btn-primary w-full py-2.5">
            Connect Gmail
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void finish(true)}
            className="notion-btn-ghost w-full py-2.5"
          >
            Skip for now
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void finish(false)}
            className="notion-btn-ghost w-full py-2.5 text-[var(--primary)]"
          >
            Continue to job sources
          </button>
        </section>
      )}

      {step === "sources" && (
        <section className="notion-card space-y-5 p-6">
          <h2 className="font-display text-xl text-[var(--ink)]">Job sources</h2>
          <p className="text-sm text-[var(--ink-muted)]">
            Enable LinkedIn, X, and Reddit via Agent-Reach. Requires cookies in ~/.agent-reach/config.yaml.
          </p>

          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => void runInstall()} className="notion-btn-ghost text-xs">
              Install Agent-Reach
            </button>
            <button type="button" disabled={busy} onClick={() => void runDoctor()} className="notion-btn-ghost text-xs">
              Run doctor
            </button>
          </div>
          {installMsg && <p className="text-xs text-[var(--ink-faint)]">{installMsg.slice(0, 200)}</p>}

          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={allowKeychain}
              onChange={(e) => setAllowKeychain(e.target.checked)}
            />
            Allow Chrome keychain (macOS — click Always Allow)
          </label>

          <div className="space-y-2">
            {NATIVE_PLATFORM_OPTIONS.map((p) => {
              const healthy = channelHealthy(p.id);
              return (
                <label key={p.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={nativeEnabled[p.id]}
                    disabled={!healthy || !allowKeychain}
                    onChange={(e) =>
                      setNativeEnabled((prev) => ({ ...prev, [p.id]: e.target.checked }))
                    }
                  />
                  <span>
                    {p.label}
                    <span className={`ml-2 text-[10px] ${healthy ? "text-emerald-600" : "text-[var(--ink-faint)]"}`}>
                      {healthy ? "ready" : "needs auth"}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>

          <button
            type="button"
            disabled={busy}
            onClick={() => void finish(true)}
            className="notion-btn-primary w-full py-2.5"
          >
            Finish setup
          </button>
        </section>
      )}
    </div>
  );
}
