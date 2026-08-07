import type { ReactNode } from "react";
import { HireMELogo } from "@/components/brand/HireMELogo";
import type { AppView } from "@/lib/api/types";

type NavItem = {
  id: AppView;
  label: string;
  icon: string;
  disabled?: boolean;
  badge?: string;
};

const NAV: NavItem[] = [
  { id: "home", label: "Dashboard", icon: "⌂" },
  { id: "signals", label: "Signals", icon: "⌖" },
  { id: "pipeline", label: "Pipeline", icon: "▦" },
  { id: "outreach", label: "Outreach", icon: "✉" },
  { id: "email", label: "Email", icon: "📧" },
  { id: "setup", label: "Setup", icon: "⚙" },
];

type Props = {
  view: AppView;
  onNavigate: (view: AppView) => void;
  onLogoClick?: () => void;
  emailConnected?: boolean;
  children: ReactNode;
};

export function AppShell({ view, onNavigate, onLogoClick, emailConnected, children }: Props) {
  return (
    <div className="flex min-h-screen bg-[var(--canvas-soft)]">
      <aside className="flex w-60 shrink-0 flex-col border-r border-[var(--hairline)] bg-[var(--sidebar-bg)]">
        <div className="px-4 py-5">
          {onLogoClick ? (
            <button
              type="button"
              onClick={onLogoClick}
              className="rounded-[var(--radius-sm)] text-left transition-opacity hover:opacity-80"
              title="Back to HireME site"
            >
              <HireMELogo size="sm" />
            </button>
          ) : (
            <HireMELogo size="sm" />
          )}
          <p className="mt-2 text-[10px] text-[var(--ink-faint)]">Résumé → match → apply</p>
        </div>
        <nav className="flex-1 space-y-0.5 px-2">
          {NAV.map((item) => {
            const active = view === item.id;
            const disabled = item.disabled;
            return (
              <button
                key={item.id}
                type="button"
                disabled={disabled}
                onClick={() => !disabled && onNavigate(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-[var(--radius-sm)] px-2.5 py-1.5 text-sm transition-colors ${
                  disabled
                    ? "cursor-not-allowed text-[var(--ink-faint)] opacity-60"
                    : active
                      ? "bg-[var(--sidebar-active)] font-medium text-[var(--ink)]"
                      : "text-[var(--ink-muted)] hover:bg-[var(--sidebar-hover)]"
                }`}
              >
                <span className="w-5 text-center text-base leading-none">{item.icon}</span>
                <span className="flex-1 text-left">{item.label}</span>
                {item.id === "email" && emailConnected && (
                  <span className="h-1.5 w-1.5 rounded-full bg-[var(--primary)]" title="Connected" />
                )}
                {item.badge && (
                  <span className="text-[10px] uppercase tracking-wide text-[var(--ink-faint)]">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-5xl px-10 py-8">{children}</div>
      </main>
    </div>
  );
}
