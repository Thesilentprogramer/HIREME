from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.domain import NormalizedLead
from backend.pipeline.quality_gate import QualityGate

SCHEMA = Path(__file__).resolve().parents[1] / "backend" / "db" / "schema.sql"


def _lead(**overrides) -> NormalizedLead:
    base = dict(
        company="Stripe",
        role="Backend Engineer",
        source_platform="wellfound",
        source_url="https://wellfound.com/jobs/1",
        jd_raw=" ".join(["We need Python Kafka distributed systems engineers."] * 20),
        posted_date=date.today(),
        location="Bangalore",
        remote=False,
        salary_raw="₹30–45 LPA",
        apply_url="https://wellfound.com/jobs/1",
        scraped_at=datetime.now(timezone.utc),
        years_required=None,
    )
    base.update(overrides)
    return NormalizedLead(**base)


@pytest.mark.parametrize(
    "overrides,passed,reason_substr",
    [
        ({}, True, None),
        ({"posted_date": date.today() - timedelta(days=45)}, False, "age"),
        ({"apply_url": None, "source_url": ""}, False, "apply URL"),
        ({"company": ""}, False, "company"),
        ({"years_required": 12}, False, "exp"),
        ({"salary_raw": "equity only", "jd_raw": "x " * 100}, False, "unpaid"),
        ({"company": "SpamCorp"}, False, "blocklist"),
        ({"jd_raw": "too short"}, False, "thin JD"),
    ],
)
def test_quality_gate_rules(overrides, passed, reason_substr):
    gate = QualityGate(blocked_companies={"spamcorp"})
    result = gate.evaluate(_lead(**overrides))
    assert result.passed is passed
    if reason_substr:
        assert reason_substr in (result.reason or "")
