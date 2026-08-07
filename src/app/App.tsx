import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { EmailView } from "@/features/email/EmailView";
import { HomeView } from "@/features/home/HomeView";
import { LandingPage } from "@/features/landing/LandingPage";
import { OnboardingWizard } from "@/features/onboarding/OnboardingWizard";
import { OutreachView } from "@/features/outreach/OutreachView";
import { KanbanBoard } from "@/features/pipeline/KanbanBoard";
import { SettingsView } from "@/features/settings/SettingsView";
import { SignalsView } from "@/features/signals/SignalsView";
import { sidecarApi } from "@/lib/api/client";
import type { AppView, OnboardingState, UserProfile } from "@/lib/api/types";

const EMPTY_PROFILE: UserProfile = {
  name: "",
  email: "",
  phone: "",
  summary: "",
  skills: [],
  roles: [],
  keywords: [],
  locations: [],
  years_experience: null,
  education: [],
  experience_bullets: [],
  resume_filename: null,
  resume_text: "",
  parsed_at: null,
};

type AppMode = "landing" | "onboarding" | "app";

export function App() {
  const [mode, setMode] = useState<AppMode>("landing");
  const [view, setView] = useState<AppView>("home");
  const [onboarding, setOnboarding] = useState<OnboardingState | null>(null);
  const [profile, setProfile] = useState<UserProfile>(EMPTY_PROFILE);
  const [forceWizard, setForceWizard] = useState(false);
  const [bootError, setBootError] = useState<string | null>(null);
  const [matching, setMatching] = useState(false);
  const [lastMatch, setLastMatch] = useState<string | null>(null);
  const [emailConnected, setEmailConnected] = useState(false);
  const [pipelineLeadId, setPipelineLeadId] = useState<string | null>(null);

  useEffect(() => {
    void sidecarApi
      .bootstrap()
      .then((data) => {
        setOnboarding(data.onboarding);
        setProfile(data.profile ?? EMPTY_PROFILE);
        const hasProfile = Boolean(data.profile?.parsed_at);
        const completed = data.onboarding.completed;
        if (hasProfile && completed) {
          setMode("app");
        } else if (hasProfile && !completed) {
          setMode("onboarding");
        }
      })
      .catch((err) => setBootError(err instanceof Error ? err.message : String(err)));
    void sidecarApi.emailStatus().then((s) => setEmailConnected(s.connected)).catch(() => {});
  }, []);

  const showWizard =
    mode === "onboarding" ||
    forceWizard ||
    !profile.parsed_at ||
    (onboarding !== null && !onboarding.completed);

  const findMatches = useCallback(async () => {
    setMatching(true);
    setLastMatch(null);
    try {
      const result = await sidecarApi.match();
      setLastMatch(
        `Matched ${result.accepted} · rejected ${result.rejected} · duplicates ${result.duplicates}`,
      );
      setView("pipeline");
    } catch (err) {
      setLastMatch(err instanceof Error ? err.message : String(err));
    } finally {
      setMatching(false);
    }
  }, []);

  const handleNavigate = (next: AppView) => {
    if (next === "setup") {
      setForceWizard(false);
      setView("setup");
    } else {
      setView(next);
    }
  };

  const openLanding = (
    <LandingPage
      onGetStarted={() => setMode("onboarding")}
      onLogin={() => {
        setMode("app");
        if (!profile.parsed_at) setForceWizard(true);
      }}
    />
  );

  if (onboarding === null && !bootError) {
    return mode === "landing" ? openLanding : (
      <div className="p-8 text-sm text-[var(--ink-muted)]">Loading…</div>
    );
  }

  if (mode === "landing") {
    return openLanding;
  }

  if (showWizard && onboarding) {
    return (
      <div className="min-h-screen bg-[var(--canvas-soft)]">
        <OnboardingWizard
          initial={onboarding}
          initialProfile={profile}
          onBack={mode === "onboarding" ? () => setMode("landing") : undefined}
          onComplete={(state, prof) => {
            setOnboarding(state);
            setProfile(prof);
            setForceWizard(false);
            setMode("app");
            setView("home");
          }}
        />
      </div>
    );
  }

  return (
    <AppShell
      view={view}
      onNavigate={handleNavigate}
      onLogoClick={() => {
        setForceWizard(false);
        setMode("landing");
      }}
      emailConnected={emailConnected}
    >
      {bootError && (
        <div className="mb-4 notion-card border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {bootError}
        </div>
      )}
      {view === "home" && (
        <HomeView
          profile={profile}
          onFindMatches={() => void findMatches()}
          matching={matching}
          lastResult={lastMatch}
          onOpenLead={(id) => {
            setPipelineLeadId(id);
            setView("pipeline");
          }}
        />
      )}
      {view === "signals" && (
        <SignalsView
          onOpenLead={(id) => {
            setPipelineLeadId(id);
            setView("pipeline");
          }}
        />
      )}
      {view === "pipeline" && (
        <KanbanBoard
          initialSelectedId={pipelineLeadId}
          onSelectedIdChange={setPipelineLeadId}
        />
      )}
      {view === "outreach" && (
        <OutreachView
          onOpenLead={(id) => {
            setPipelineLeadId(id);
            setView("pipeline");
          }}
        />
      )}
      {view === "email" && <EmailView />}
      {view === "setup" && (
        <SettingsView onEditProfile={() => setForceWizard(true)} />
      )}
    </AppShell>
  );
}
