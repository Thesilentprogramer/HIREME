from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.config import Settings
from backend.db.ports import LeadStore
from backend.pipeline.intake import IntakeResult, intake
from backend.pipeline.quality_gate import QualityGate
from backend.profile.models import UserProfile
from backend.scrapers.fetch_client import FetchClient, _infer_company_role
from backend.vectors.store import VectorStore


def parse_jd_page(url: str, text: str) -> tuple[str, str, str]:
    """Extract title line and infer company/role from fetched page text."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    title = lines[0] if lines else ""
    company, role = _infer_company_role(title, text, url)
    if company == "Unknown" and len(lines) > 1:
        company, role = _infer_company_role(lines[1], text, url)
    return title, company, role


def build_raw_from_url(
    url: str,
    jd_text: str,
    *,
    company: str | None = None,
    role: str | None = None,
) -> dict[str, Any]:
    title, inferred_company, inferred_role = parse_jd_page(url, jd_text)
    return {
        "company": company or inferred_company,
        "role": role or inferred_role or title or "Role",
        "source_platform": "url_paste",
        "source_url": url,
        "url": url,
        "apply_url": url,
        "jd_raw": jd_text,
        "description": jd_text,
        "location": None,
        "remote": "remote" in jd_text.lower(),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


async def intake_from_url(
    url: str,
    *,
    store: LeadStore,
    settings: Settings,
    profile: UserProfile | None = None,
    fetch: FetchClient | None = None,
) -> dict[str, Any]:
    url = url.strip()
    if not url.startswith("http"):
        return {"ok": False, "error": "invalid URL", "allow_manual": True}

    if await store.exists_by_url(url):
        existing = next(
            (lead for lead in await store.list_all() if lead.source_url == url),
            None,
        )
        return {
            "ok": True,
            "duplicate": True,
            "lead": existing.to_dict() if existing else None,
        }

    client = fetch or FetchClient(
        exa_api_key=settings.exa_api_key,
        jina_api_key=settings.jina_api_key,
    )
    jd_text = await client.read(url)
    if len(jd_text.strip()) < 80:
        return {
            "ok": False,
            "error": "Could not fetch job description from URL",
            "allow_manual": True,
        }

    raw = build_raw_from_url(url, jd_text)
    if profile and profile.is_ready():
        vectors = VectorStore(settings.data_dir)
        api_key = settings.nvidia_api_key
        raw["match_score"] = await vectors.score_hit(raw, profile, api_key=api_key)

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )
    result: IntakeResult = await intake(
        [raw], store, gate, summariser=None, default_platform="url_paste"
    )

    if result["accepted"]:
        lead = result["accepted"][0]
        return {"ok": True, "duplicate": False, "lead": lead.to_dict()}

    if result["rejected"]:
        _, reason = result["rejected"][0]
        return {"ok": False, "error": reason, "allow_manual": True}

    return {"ok": False, "error": "intake failed", "allow_manual": True}


async def intake_manual(
    *,
    company: str,
    role: str,
    jd_raw: str,
    store: LeadStore,
    settings: Settings,
    profile: UserProfile | None = None,
    apply_url: str | None = None,
    source_url: str | None = None,
) -> dict[str, Any]:
    url = (source_url or apply_url or f"manual://{company}/{role}").strip()
    if await store.exists_by_url(url):
        existing = next(
            (lead for lead in await store.list_all() if lead.source_url == url),
            None,
        )
        return {
            "ok": True,
            "duplicate": True,
            "lead": existing.to_dict() if existing else None,
        }

    raw = {
        "company": company.strip(),
        "role": role.strip(),
        "source_platform": "manual",
        "source_url": url,
        "url": url,
        "apply_url": apply_url or url,
        "jd_raw": jd_raw.strip(),
        "description": jd_raw.strip(),
        "location": None,
        "remote": "remote" in jd_raw.lower(),
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }

    if profile and profile.is_ready():
        vectors = VectorStore(settings.data_dir)
        api_key = settings.nvidia_api_key
        raw["match_score"] = await vectors.score_hit(raw, profile, api_key=api_key)

    gate = QualityGate(
        max_seniority_years=settings.max_seniority_years,
        blocked_companies=settings.blocklist,
    )
    result: IntakeResult = await intake(
        [raw], store, gate, summariser=None, default_platform="manual"
    )

    if result["accepted"]:
        return {"ok": True, "duplicate": False, "lead": result["accepted"][0].to_dict()}

    if result["rejected"]:
        _, reason = result["rejected"][0]
        return {"ok": False, "error": reason, "allow_manual": False}

    return {"ok": False, "error": "intake failed", "allow_manual": False}
