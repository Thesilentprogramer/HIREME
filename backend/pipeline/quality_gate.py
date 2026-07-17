from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import re

from backend.domain import NormalizedLead


@dataclass(frozen=True)
class GateResult:
    passed: bool
    reason: str | None = None


class QualityGate:
    """Deterministic lead filters. Independent of scrapers and persistence."""

    def __init__(
        self,
        *,
        max_age_days: int = 30,
        max_seniority_years: int = 8,
        min_jd_words: int = 80,
        blocked_companies: set[str] | None = None,
    ) -> None:
        self.max_age_days = max_age_days
        self.max_seniority_years = max_seniority_years
        self.min_jd_words = min_jd_words
        self.blocked_companies = blocked_companies or set()

    def evaluate(self, lead: NormalizedLead) -> GateResult:
        for rule in (
            self._age,
            self._apply_url,
            self._company_name,
            self._seniority,
            self._unpaid,
            self._blocklist,
            self._thin_jd,
        ):
            result = rule(lead)
            if not result.passed:
                return result
        return GateResult(passed=True)

    def _age(self, lead: NormalizedLead) -> GateResult:
        if lead.posted_date is None:
            return GateResult(passed=True)
        cutoff = date.today() - timedelta(days=self.max_age_days)
        if lead.posted_date < cutoff:
            return GateResult(passed=False, reason=f"age > {self.max_age_days}d")
        return GateResult(passed=True)

    def _apply_url(self, lead: NormalizedLead) -> GateResult:
        url = lead.apply_url or lead.source_url
        if not url or not url.startswith("http"):
            return GateResult(passed=False, reason="no apply URL")
        return GateResult(passed=True)

    def _company_name(self, lead: NormalizedLead) -> GateResult:
        if not lead.company or not lead.company.strip():
            return GateResult(passed=False, reason="no company name")
        return GateResult(passed=True)

    def _seniority(self, lead: NormalizedLead) -> GateResult:
        years = lead.years_required
        if years is None:
            years = _extract_years(lead.jd_raw)
        if years is not None and years > self.max_seniority_years:
            return GateResult(
                passed=False,
                reason=f"exp > ceiling ({years} > {self.max_seniority_years})",
            )
        return GateResult(passed=True)

    def _unpaid(self, lead: NormalizedLead) -> GateResult:
        haystack = f"{lead.salary_raw or ''} {lead.jd_raw}".lower()
        unpaid_signals = (
            "unpaid",
            "equity only",
            "equity-only",
            "commission only",
            "commission-only",
            "no salary",
            "stipend only",
        )
        if any(s in haystack for s in unpaid_signals):
            return GateResult(passed=False, reason="unpaid/equity-only")
        return GateResult(passed=True)

    def _blocklist(self, lead: NormalizedLead) -> GateResult:
        if lead.company.strip().lower() in self.blocked_companies:
            return GateResult(passed=False, reason="blocklist company")
        return GateResult(passed=True)

    def _thin_jd(self, lead: NormalizedLead) -> GateResult:
        words = len(re.findall(r"\w+", lead.jd_raw or ""))
        if words < self.min_jd_words:
            return GateResult(passed=False, reason=f"thin JD < {self.min_jd_words}w")
        return GateResult(passed=True)


def _extract_years(jd: str) -> int | None:
    match = re.search(
        r"(\d+)\+?\s*(?:\+|to|-|–)?\s*(?:\d+\s*)?years?\s+(?:of\s+)?experience",
        jd,
        re.IGNORECASE,
    )
    if not match:
        return None
    return int(match.group(1))
