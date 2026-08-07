import { describe, expect, it } from "vitest";
import type { Lead } from "@/lib/api/types";
import {
  DEFAULT_FILTERS,
  applySmartFilters,
  isApplyReady,
} from "@/features/pipeline/leadFilters";

function lead(partial: Partial<Lead> & Pick<Lead, "id" | "company" | "role">): Lead {
  return {
    source_platform: "wellfound",
    source_url: `https://example.com/${partial.id}`,
    apply_url: null,
    jd_raw: "",
    jd_summary: null,
    deadline: null,
    salary_range: null,
    location: null,
    remote: false,
    stage: "saved",
    fit_score: null,
    quality_score: null,
    match_score: 80,
    hiring_manager_id: null,
    tailored_resume_tex: null,
    tailored_resume_pdf: null,
    cover_note: null,
    applied_at: null,
    application_receipt: null,
    tailor_draft: null,
    created_at: new Date().toISOString(),
    last_updated: null,
    ...partial,
  };
}

describe("isApplyReady", () => {
  it("requires saved stage and tailored pdf", () => {
    expect(
      isApplyReady(
        lead({
          id: "1",
          company: "A",
          role: "B",
          tailored_resume_pdf: "/tmp/x.pdf",
        }),
      ),
    ).toBe(true);
    expect(
      isApplyReady(
        lead({ id: "2", company: "A", role: "B", stage: "applied", tailored_resume_pdf: "/x" }),
      ),
    ).toBe(false);
  });
});

describe("applySmartFilters", () => {
  const leads = [
    lead({ id: "1", company: "Stripe", role: "Backend", match_score: 90, remote: true }),
    lead({
      id: "2",
      company: "Notion",
      role: "Frontend",
      match_score: 50,
      tailored_resume_pdf: "/x.pdf",
    }),
  ];

  it("filters by match score range", () => {
    const out = applySmartFilters(leads, {
      ...DEFAULT_FILTERS,
      matchMin: 70,
      matchMax: 100,
    });
    expect(out).toHaveLength(1);
    expect(out[0].company).toBe("Stripe");
  });

  it("filters remote only", () => {
    const out = applySmartFilters(leads, { ...DEFAULT_FILTERS, remoteOnly: true });
    expect(out).toHaveLength(1);
    expect(out[0].company).toBe("Stripe");
  });

  it("filters has tailored resume", () => {
    const out = applySmartFilters(leads, { ...DEFAULT_FILTERS, hasTailored: true });
    expect(out).toHaveLength(1);
    expect(out[0].company).toBe("Notion");
  });
});
