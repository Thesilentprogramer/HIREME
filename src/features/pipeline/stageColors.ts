import type { Stage } from "@/lib/api/types";

export const STAGE_COLORS: Record<Stage, string> = {
  saved: "#6366f1",
  applied: "#10b981",
  screening: "#3b82f6",
  interview: "#8b5cf6",
  offer: "#f59e0b",
  rejected: "#ef4444",
  closed: "#9ca3af",
};

export function stageColor(stage: Stage | string): string {
  return STAGE_COLORS[stage as Stage] ?? STAGE_COLORS.saved;
}
