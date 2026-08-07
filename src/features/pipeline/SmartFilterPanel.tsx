import type { Lead, Stage } from "@/lib/api/types";
import {
  DEFAULT_FILTERS,
  type DateAddedFilter,
  type SmartFilterState,
} from "./leadFilters";
import { FILTER_PLATFORMS } from "@/lib/platformLabels";

type Props = {
  leads: Lead[];
  filters: SmartFilterState;
  onChange: (filters: SmartFilterState) => void;
  open: boolean;
  onToggle: () => void;
};

const STAGES: Stage[] = [
  "saved",
  "applied",
  "screening",
  "interview",
  "offer",
  "rejected",
  "closed",
];

export function SmartFilterPanel({ leads, filters, onChange, open, onToggle }: Props) {
  void leads;

  function patch(partial: Partial<SmartFilterState>) {
    onChange({ ...filters, ...partial });
  }

  function toggleStage(stage: Stage) {
    const stages = filters.stages.includes(stage)
      ? filters.stages.filter((s) => s !== stage)
      : [...filters.stages, stage];
    patch({ stages });
  }

  function togglePlatform(platform: string) {
    const platformsSel = filters.platforms.includes(platform)
      ? filters.platforms.filter((p) => p !== platform)
      : [...filters.platforms, platform];
    patch({ platforms: platformsSel });
  }

  return (
    <div className="space-y-2">
      <button type="button" onClick={onToggle} className="notion-btn-ghost text-xs">
        {open ? "Hide filters" : "Smart filters"}
      </button>
      {open && (
        <div className="notion-card space-y-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-medium text-[var(--ink-faint)]">Advanced filters</p>
            <button
              type="button"
              onClick={() => onChange({ ...DEFAULT_FILTERS })}
              className="text-xs text-[var(--primary)] hover:underline"
            >
              Reset
            </button>
          </div>

          <label className="block text-xs">
            <span className="text-[var(--ink-muted)]">Search</span>
            <input
              type="search"
              value={filters.search}
              onChange={(e) => patch({ search: e.target.value })}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-1.5 text-sm"
              placeholder="Company, role, platform…"
            />
          </label>

          <div>
            <p className="text-xs text-[var(--ink-muted)]">
              Match score: {filters.matchMin}% – {filters.matchMax}%
            </p>
            <div className="mt-2 flex gap-3">
              <input
                type="range"
                min={0}
                max={100}
                value={filters.matchMin}
                onChange={(e) =>
                  patch({ matchMin: Math.min(Number(e.target.value), filters.matchMax) })
                }
                className="flex-1"
              />
              <input
                type="range"
                min={0}
                max={100}
                value={filters.matchMax}
                onChange={(e) =>
                  patch({ matchMax: Math.max(Number(e.target.value), filters.matchMin) })
                }
                className="flex-1"
              />
            </div>
          </div>

          <div>
            <p className="text-xs text-[var(--ink-muted)]">Stages</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {STAGES.map((stage) => (
                <button
                  key={stage}
                  type="button"
                  onClick={() => toggleStage(stage)}
                  className={`rounded-full px-2 py-0.5 text-[10px] capitalize ${
                    filters.stages.includes(stage)
                      ? "bg-[var(--primary)] text-white"
                      : "bg-[var(--canvas-soft)] text-[var(--ink-muted)]"
                  }`}
                >
                  {stage}
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="text-xs text-[var(--ink-muted)]">Source platform</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {FILTER_PLATFORMS.map((platform) => (
                <button
                  key={platform.id}
                  type="button"
                  onClick={() => togglePlatform(platform.id)}
                  className={`rounded-full px-2 py-0.5 text-[10px] ${
                    filters.platforms.includes(platform.id)
                      ? "bg-[var(--primary)] text-white"
                      : "bg-[var(--canvas-soft)] text-[var(--ink-muted)]"
                  }`}
                >
                  {platform.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-3 text-xs text-[var(--ink-secondary)]">
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={filters.remoteOnly}
                onChange={(e) => patch({ remoteOnly: e.target.checked })}
              />
              Remote only
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={filters.hasTailored === true}
                onChange={(e) => patch({ hasTailored: e.target.checked ? true : null })}
              />
              Has tailored résumé
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={filters.hasReceipt === true}
                onChange={(e) => patch({ hasReceipt: e.target.checked ? true : null })}
              />
              Has receipt
            </label>
          </div>

          <label className="block text-xs">
            <span className="text-[var(--ink-muted)]">Date added</span>
            <select
              value={filters.dateAdded}
              onChange={(e) => patch({ dateAdded: e.target.value as DateAddedFilter })}
              className="mt-1 w-full rounded-[var(--radius-sm)] border border-[var(--hairline)] px-3 py-1.5 text-sm"
            >
              <option value="all">All time</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
            </select>
          </label>
        </div>
      )}
    </div>
  );
}
