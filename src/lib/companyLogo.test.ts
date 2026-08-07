import { describe, expect, it } from "vitest";
import {
  avatarColor,
  companyDomain,
  initialsFor,
  matchTier,
} from "@/lib/companyLogo";

describe("companyDomain", () => {
  it("parses apply_url host", () => {
    expect(
      companyDomain({
        apply_url: "https://jobs.stripe.com/listing/123",
        source_url: "",
        company: "Stripe",
      }),
    ).toBe("jobs.stripe.com");
  });

  it("falls back to company slug", () => {
    expect(
      companyDomain({
        apply_url: null,
        source_url: "",
        company: "Stripe",
      }),
    ).toBe("stripe.com");
  });
});

describe("initialsFor", () => {
  it("uses two letters for multi-word companies", () => {
    expect(initialsFor("Goldman Sachs")).toBe("GS");
  });
});

describe("avatarColor", () => {
  it("is stable for same company", () => {
    expect(avatarColor("Acme")).toBe(avatarColor("Acme"));
  });
});

describe("matchTier", () => {
  it("labels excellent at 90+", () => {
    expect(matchTier(96)).toBe("excellent");
    expect(matchTier(80)).toBe("great");
  });
});
