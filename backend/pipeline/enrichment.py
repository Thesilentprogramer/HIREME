from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.db.ports import LeadStore
from backend.domain import Company, HiringManager
from backend.pipeline.context_budget import budget_text, clip_page, prefer_jd_blurb
from backend.scrapers.ports import AgentReachClient

COMPANY_SYSTEM = """Extract company intelligence as JSON only.
Keys: funding_stage, tech_stack (array), team_size, glassdoor_score (number|null),
red_flags (array), recent_news (array of {headline,url}).
Use null/[] when unknown. Do not invent URLs."""

HM_SYSTEM = """Extract hiring manager intelligence as JSON only.
Keys: name, title, linkedin_url, twitter_url, last_active.
Use null when unknown. Do not invent URLs."""


async def enrich_company(
    company_name: str,
    *,
    store: LeadStore,
    client: AgentReachClient,
    llm: LlmPort,
    jd_blurb: str = "",
    location: str = "",
    force: bool = False,
) -> tuple[Company | None, bool]:
    """Returns (company, cached)."""
    existing = await store.get_company_by_name(company_name)
    if not force and existing and existing.researched_at:
        return existing, True

    snippets: list[str] = []
    if jd_blurb:
        snippets.append(f"Role context:\n{jd_blurb}")

    search_hits = await client.search(
        "web",
        [company_name, "glassdoor", "employees", "funding"],
        location,
        query_template=f"{company_name} company glassdoor employees funding",
    )
    for hit in search_hits[:2]:
        url = hit.get("source_url") or hit.get("url") or ""
        snippet = hit.get("jd_raw") or hit.get("description") or ""
        if url:
            page = await client.read(url)
            snippets.append(f"Source {url}:\n{clip_page(page or snippet)}")
        elif snippet:
            snippets.append(clip_page(snippet))

    user_prompt = budget_text(
        [f"Company: {company_name}", *snippets],
        max_chars=3500,
    )
    structured = await llm.complete_json(COMPANY_SYSTEM, user_prompt)
    data = structured if isinstance(structured, dict) else {}
    # tolerate nested {"company": {...}}
    if isinstance(data.get("company"), dict):
        data = data["company"]

    company_obj = Company(
        name=company_name,
        funding_stage=data.get("funding_stage"),
        tech_stack=list(data.get("tech_stack") or []),
        team_size=data.get("team_size"),
        recent_news=list(data.get("recent_news") or []),
        glassdoor_score=_as_float(data.get("glassdoor_score")),
        red_flags=list(data.get("red_flags") or []),
        researched_at=datetime.now(timezone.utc),
    )
    await store.upsert_company(company_obj)
    return await store.get_company_by_name(company_name), False


async def enrich_hiring_manager(
    lead_id: str,
    *,
    store: LeadStore,
    client: AgentReachClient,
    llm: LlmPort,
    force: bool = False,
) -> tuple[HiringManager | None, bool]:
    """Returns (hm, cached)."""
    lead = await store.get(lead_id)
    if lead is None:
        return None, False

    if not force and lead.hiring_manager_id:
        hm = await store.get_hiring_manager(lead.hiring_manager_id)
        if hm:
            return hm, True

    blurb = prefer_jd_blurb(lead.jd_summary, lead.jd_raw)
    snippets: list[str] = [f"Company: {lead.company}\nRole: {lead.role}\nJD:\n{blurb}"]

    hm_hits = await client.search(
        "web",
        [lead.company, lead.role, "hiring manager", "engineering manager", "linkedin"],
        "",
        query_template=f"{lead.company} {lead.role} hiring manager OR engineering manager site:linkedin.com",
    )
    for hit in hm_hits[:2]:
        snippets.append(
            clip_page(
                f"Candidate: {hit.get('role')} @ {hit.get('company')} "
                f"{hit.get('source_url')} — {hit.get('jd_raw', '')}",
                max_chars=400,
            )
        )

    user_prompt = budget_text(snippets, max_chars=2800)
    structured = await llm.complete_json(HM_SYSTEM, user_prompt)
    data = structured if isinstance(structured, dict) else {}
    if isinstance(data.get("hiring_manager"), dict):
        data = data["hiring_manager"]

    if not (data.get("name") or data.get("linkedin_url")):
        return None, False

    hm_obj = HiringManager(
        name=str(data.get("name") or "Unknown"),
        lead_id=lead.id,
        title=data.get("title"),
        linkedin_url=data.get("linkedin_url"),
        twitter_url=data.get("twitter_url"),
        last_active=data.get("last_active"),
    )
    await store.insert_hiring_manager(hm_obj)
    await store.update_hiring_manager_id(lead.id, hm_obj.id)
    return hm_obj, False


async def enrich_lead(
    lead_id: str,
    *,
    store: LeadStore,
    client: AgentReachClient,
    llm: LlmPort,
    force: bool = False,
) -> dict[str, Any]:
    """Orchestrate company (cached) + HM enrich with ContextBudget."""
    lead = await store.get(lead_id)
    if lead is None:
        return {"ok": False, "error": "lead not found"}

    blurb = prefer_jd_blurb(lead.jd_summary, lead.jd_raw)
    company, company_cached = await enrich_company(
        lead.company,
        store=store,
        client=client,
        llm=llm,
        jd_blurb=blurb,
        location=lead.location or "",
        force=force,
    )
    hm, hm_cached = await enrich_hiring_manager(
        lead_id,
        store=store,
        client=client,
        llm=llm,
        force=force,
    )
    lead = await store.get(lead_id) or lead

    return {
        "ok": True,
        "cached": company_cached and hm_cached,
        "company_cached": company_cached,
        "hm_cached": hm_cached,
        "lead": lead.to_dict(),
        "company": company.to_dict() if company else None,
        "hiring_manager": hm.to_dict() if hm else None,
    }


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
