import { useState } from "react";
import type { Lead } from "@/lib/api/types";
import {
  avatarColor,
  companyDomain,
  faviconUrl,
  initialsFor,
  matchLabel,
  matchTier,
} from "@/lib/companyLogo";

type Props = {
  lead: Lead;
  selected?: boolean;
  stageColor?: string;
  onClick?: () => void;
  draggable?: boolean;
  onDragStart?: () => void;
  onDragEnd?: () => void;
  className?: string;
};

export function LeadCard({
  lead,
  selected = false,
  stageColor,
  onClick,
  draggable,
  onDragStart,
  onDragEnd,
  className = "",
}: Props) {
  const domain = companyDomain(lead);
  const [imgFailed, setImgFailed] = useState(false);
  const tier = matchTier(lead.match_score);
  const tierLabel = matchLabel(tier);

  const badgeClass =
    tier === "excellent"
      ? "bg-emerald-100 text-emerald-800"
      : tier === "great"
        ? "bg-blue-100 text-[var(--primary)]"
        : tier === "good"
          ? "bg-amber-100 text-amber-800"
          : "bg-[var(--canvas-soft)] text-[var(--ink-muted)]";

  const content = (
    <>
      <div className="flex gap-3">
        {domain && !imgFailed ? (
          <img
            src={faviconUrl(domain)}
            alt=""
            width={36}
            height={36}
            className="h-9 w-9 shrink-0 rounded-lg border border-[var(--hairline)] bg-white object-contain p-0.5"
            onError={() => setImgFailed(true)}
          />
        ) : (
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-sm font-semibold text-white"
            style={{ backgroundColor: avatarColor(lead.company) }}
          >
            {initialsFor(lead.company)}
          </div>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <p className="truncate text-sm font-semibold text-[var(--ink)]">{lead.company}</p>
            {lead.match_score != null && (
              <div className={`shrink-0 rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${badgeClass}`}>
                {Math.round(lead.match_score)}
                {tierLabel ? (
                  <span className="ml-1 hidden font-normal opacity-80 sm:inline">{tierLabel}</span>
                ) : null}
              </div>
            )}
          </div>
          <p className="mt-0.5 line-clamp-2 text-xs leading-snug text-[var(--ink-muted)]">{lead.role}</p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px] text-[var(--ink-faint)]">
            <span className="rounded-full bg-[var(--canvas-soft)] px-1.5 py-0.5">{lead.source_platform}</span>
            {lead.remote && (
              <span className="rounded-full bg-[var(--canvas-soft)] px-1.5 py-0.5">Remote</span>
            )}
            {lead.location && !lead.remote && (
              <span className="truncate">{lead.location}</span>
            )}
          </div>
        </div>
      </div>
    </>
  );

  const cardClass = [
    "notion-card w-full border-l-4 p-3 text-left transition-all duration-150",
    selected ? "ring-2 ring-[var(--primary)] ring-offset-1" : "hover:shadow-md hover:scale-[1.01]",
    className,
  ].join(" ");

  const style = stageColor ? { borderLeftColor: stageColor } : undefined;

  if (onClick) {
    return (
      <button
        type="button"
        draggable={draggable}
        onDragStart={onDragStart}
        onDragEnd={onDragEnd}
        onClick={onClick}
        className={cardClass}
        style={style}
      >
        {content}
      </button>
    );
  }

  return (
    <div className={cardClass} style={style}>
      {content}
    </div>
  );
}
