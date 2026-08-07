import { useCallback, useEffect, useMemo, useState } from "react";
import { PasteJobUrlBar } from "@/features/intake/PasteJobUrlBar";
import { LeadCard } from "@/components/leads/LeadCard";
import { sidecarApi } from "@/lib/api/client";
import type { Lead, Stage } from "@/lib/api/types";
import { ApplicationReceiptModal } from "./ApplicationReceiptModal";
import { LeadDetailPanel } from "./LeadDetailPanel";
import {
  DEFAULT_FILTERS,
  applySmartFilters,
} from "./leadFilters";
import { SmartFilterPanel } from "./SmartFilterPanel";
import { stageColor } from "./stageColors";

const FILTER_STORAGE_KEY = "hireme.smartFilters";

function loadStoredFilters(): typeof DEFAULT_FILTERS {
  try {
    const raw = localStorage.getItem(FILTER_STORAGE_KEY);
    if (!raw) return DEFAULT_FILTERS;
    const parsed = JSON.parse(raw) as typeof DEFAULT_FILTERS;
    return { ...DEFAULT_FILTERS, ...parsed };
  } catch {
    return DEFAULT_FILTERS;
  }
}
const COLUMNS: { id: Stage; label: string }[] = [
  { id: "saved", label: "Saved" },
  { id: "applied", label: "Applied" },
  { id: "screening", label: "Screening" },
  { id: "interview", label: "Interview" },
  { id: "offer", label: "Offer" },
  { id: "rejected", label: "Rejected" },
  { id: "closed", label: "Closed" },
];

type Props = {
  initialSelectedId?: string | null;
  onSelectedIdChange?: (id: string | null) => void;
};

export function KanbanBoard({ initialSelectedId, onSelectedIdChange }: Props) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [matching, setMatching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastMatch, setLastMatch] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(initialSelectedId ?? null);
  const [dragId, setDragId] = useState<string | null>(null);
  const [filters, setFilters] = useState(loadStoredFilters);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [receiptLead, setReceiptLead] = useState<Lead | null>(null);
  const [showPaste, setShowPaste] = useState(false);

  useEffect(() => {
    if (initialSelectedId) setSelectedId(initialSelectedId);
  }, [initialSelectedId]);

  function selectLead(id: string | null) {
    setSelectedId(id);
    onSelectedIdChange?.(id);
  }

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await sidecarApi.bootstrap();
      setLeads(data.leads);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    localStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify(filters));
  }, [filters]);

  const filtered = useMemo(
    () => applySmartFilters(leads, filters),
    [leads, filters],
  );

  const byStage = useMemo(() => {
    const map: Record<string, Lead[]> = {};
    for (const col of COLUMNS) map[col.id] = [];
    for (const lead of filtered) {
      const stage = lead.stage in map ? lead.stage : "saved";
      map[stage].push(lead);
    }
    return map;
  }, [filtered]);

  async function findMatches() {
    setMatching(true);
    setError(null);
    try {
      const result = await sidecarApi.match();
      setLastMatch(
        `Matched ${result.accepted} · rejected ${result.rejected} · duplicates ${result.duplicates}`,
      );
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setMatching(false);
    }
  }

  async function moveLead(leadId: string, stage: Stage) {
    const lead = leads.find((l) => l.id === leadId);
    if (!lead) return;

    if (stage === "applied") {
      setReceiptLead(lead);
      return;
    }

    const prev = leads;
    setLeads((list) => list.map((l) => (l.id === leadId ? { ...l, stage } : l)));
    try {
      await sidecarApi.patchStage(leadId, stage);
    } catch (err) {
      setLeads(prev);
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  function handleLeadAdded(lead: Lead) {
    setLeads((list) => {
      if (list.some((l) => l.id === lead.id)) return list;
      return [lead, ...list];
    });
    setShowPaste(false);
  }

  return (
    <div className="animate-fade-in space-y-6">
      <header>
        <h1 className="notion-page-title">Pipeline</h1>
        <p className="mt-1 text-sm text-[var(--ink-muted)]">
          Drag cards to update stage · ranked by semantic match
        </p>
      </header>

      <div className="flex flex-wrap items-start gap-2">
        <button type="button" onClick={() => void findMatches()} disabled={matching} className="notion-btn-primary">
          {matching ? "Finding…" : "Find matches"}
        </button>
        <button type="button" onClick={() => void refresh()} className="notion-btn-ghost">
          Refresh
        </button>
        <button type="button" onClick={() => setShowPaste((v) => !v)} className="notion-btn-ghost">
          {showPaste ? "Hide URL form" : "Add job URL"}
        </button>
        {lastMatch && <span className="text-sm text-[var(--ink-faint)]">{lastMatch}</span>}
      </div>

      {showPaste && (
        <div className="notion-card p-4">
          <PasteJobUrlBar onAdded={handleLeadAdded} compact />
        </div>
      )}

      <SmartFilterPanel
        leads={leads}
        filters={filters}
        onChange={setFilters}
        open={filtersOpen}
        onToggle={() => setFiltersOpen((v) => !v)}
      />

      {error && (
        <div className="notion-card border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
      )}

      {loading ? (
        <p className="text-sm text-[var(--ink-muted)]">Loading…</p>
      ) : leads.length === 0 ? (
        <div className="notion-card border-dashed p-12 text-center">
          <p className="text-[var(--ink-muted)]">No jobs yet — paste a URL or find matches</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="notion-card border-dashed p-12 text-center">
          <p className="text-[var(--ink-muted)]">No leads match your filters</p>
        </div>
      ) : (
        <div className="flex gap-3 overflow-x-auto pb-4">
          {COLUMNS.map((col) => (
            <div
              key={col.id}
              className="w-64 shrink-0"
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => {
                if (dragId) void moveLead(dragId, col.id);
                setDragId(null);
              }}
            >
              <div className="mb-2 flex items-baseline justify-between px-1">
                <h2
                  className="text-xs font-medium uppercase tracking-wide"
                  style={{ color: stageColor(col.id) }}
                >
                  {col.label}
                </h2>
                <span className="text-xs text-[var(--ink-faint)]">{byStage[col.id]?.length ?? 0}</span>
              </div>
              <div className="min-h-[420px] space-y-2 rounded-[var(--radius-md)] bg-[var(--canvas-soft)] p-2">
                {(byStage[col.id] ?? []).length === 0 ? (
                  <div className="flex min-h-[120px] items-center justify-center rounded-[var(--radius-sm)] border-2 border-dashed border-[var(--hairline)] px-3 py-8 text-center text-xs text-[var(--ink-faint)]">
                    Drop here
                  </div>
                ) : (
                  (byStage[col.id] ?? []).map((lead) => (
                    <LeadCard
                      key={lead.id}
                      lead={lead}
                      selected={lead.id === selectedId}
                      stageColor={stageColor(col.id)}
                      draggable
                      onDragStart={() => setDragId(lead.id)}
                      onDragEnd={() => setDragId(null)}
                      onClick={() => selectLead(lead.id)}
                    />
                  ))
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedId && (
        <LeadDetailPanel
          leadId={selectedId}
          onClose={() => selectLead(null)}
          onLeadUpdated={(lead) => setLeads((list) => list.map((l) => (l.id === lead.id ? lead : l)))}
          onRequestApply={(lead) => setReceiptLead(lead)}
        />
      )}

      {receiptLead && (
        <ApplicationReceiptModal
          lead={receiptLead}
          onClose={() => setReceiptLead(null)}
          onApplied={(lead) => {
            setLeads((list) => list.map((l) => (l.id === lead.id ? lead : l)));
            setReceiptLead(null);
          }}
        />
      )}
    </div>
  );
}
