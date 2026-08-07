from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from backend.adapters.llm_openai_compatible import build_llm
from backend.adapters.summariser_ollama import build_summariser, summariser_health
from backend.config import Settings, reload_settings
from backend.domain import Stage, is_apply_ready
from backend.onboarding import OnboardingStore
from backend.pipeline.enrichment import enrich_lead
from backend.pipeline.match_run import match_run
from backend.pipeline.scrape_run import scrape_run
from backend.pipeline.summarise import summarise_lead
from backend.pipeline.url_intake import intake_from_url, intake_manual
from backend.profile.parser import parse_resume_text
from backend.profile.store import ProfileStore
from backend.resume.tailor import compile_tailor_draft, run_tailor_pipeline
from backend.email.gmail import GmailClient
from backend.email.poll import draft_email_for_lead, poll_and_classify
from backend.outreach.run import generate_outreach_drafts
from backend.pipeline.boards_run import boards_run
from backend.pipeline.signals_run import save_feed_post_to_pipeline, signals_run
from backend.scrapers.agent_reach import CliAgentReachClient
from backend.scheduler.service import (
    configure_boards_job,
    configure_email_poll_job,
    configure_match_job,
    scheduler_status,
)
from backend.settings.app_settings import WEB_PLATFORM_IDS, AppSettingsStore
from backend.settings.store import ALLOWED_EMAIL_INTERVALS, ALLOWED_INTERVALS, SchedulerSettingsStore
from backend.vectors.store import VectorStore

router = APIRouter()


class ScrapeRequest(BaseModel):
    platforms: list[str] | None = None
    keywords: list[str] | None = None
    location: str | None = None
    max_results_per_platform: int = Field(default=20, ge=1, le=100)


class MatchRequest(BaseModel):
    platforms: list[str] | None = None
    max_results_per_platform: int = Field(default=15, ge=1, le=100)


class StagePatch(BaseModel):
    stage: str


class ProfilePatch(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    summary: str | None = None
    skills: list[str] | None = None
    roles: list[str] | None = None
    keywords: list[str] | None = None
    locations: list[str] | None = None


class OnboardingCompleteBody(BaseModel):
    skipped_auth: list[str] = Field(default_factory=list)
    platforms_ready: list[str] = Field(default_factory=list)
    resume_uploaded: bool = False


class FromUrlBody(BaseModel):
    url: str


class ManualLeadBody(BaseModel):
    company: str
    role: str
    jd_raw: str
    apply_url: str | None = None
    source_url: str | None = None


class ApplyBody(BaseModel):
    confirmed: bool = False
    user_notes: str | None = None


class TailorRegenerateBody(BaseModel):
    user_note: str | None = None


class DraftRequest(BaseModel):
    lead_id: str
    draft_types: list[str] | None = None


class OutreachDraftPatch(BaseModel):
    content: str


class SchedulerPatch(BaseModel):
    match_enabled: bool | None = None
    match_interval_hours: int | None = None
    email_poll_enabled: bool | None = None
    email_poll_interval_minutes: int | None = None
    boards_enabled: bool | None = None
    boards_interval_hours: int | None = None


class AppSettingsPatch(BaseModel):
    exa_api_key: str | None = None
    jina_api_key: str | None = None
    nvidia_api_key: str | None = None
    openai_api_key: str | None = None
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    blocked_companies: str | None = None
    summariser_enabled: bool | None = None
    summariser_provider: str | None = None
    summariser_model: str | None = None
    summariser_base_url: str | None = None
    allow_keychain_platforms: bool | None = None
    web_platforms: dict[str, bool] | None = None
    linkedin_enabled: bool | None = None
    twitter_enabled: bool | None = None
    reddit_enabled: bool | None = None
    careers_boards: list[dict[str, Any]] | None = None


def _scheduler_store(settings: Settings) -> SchedulerSettingsStore:
    return SchedulerSettingsStore(settings.scheduler_path)


def _app_settings_store(settings: Settings) -> AppSettingsStore:
    return AppSettingsStore(settings.app_settings_path)


def _apply_secret_patch(current: str, patch: str | None) -> str:
    if patch is None:
        return current
    stripped = patch.strip()
    if not stripped or stripped.replace("*", "") == "":
        return current
    return stripped


def _reload_runtime_settings(request: Request) -> Settings:
    settings = reload_settings()
    request.app.state.settings = settings
    request.app.state.llm = build_llm(
        settings.llm_provider,
        nvidia_api_key=settings.nvidia_api_key,
        openai_api_key=settings.openai_api_key,
        llm_model=settings.llm_model,
        llm_base_url=settings.llm_base_url,
    )
    request.app.state.summariser = build_summariser(
        settings.summariser_provider,
        settings.summariser_model,
        settings.summariser_enabled,
        base_url=settings.summariser_base_url,
    )
    return settings


def _gmail(request: Request) -> GmailClient:
    existing = getattr(request.app.state, "gmail", None)
    if existing is not None:
        return existing
    settings: Settings = request.app.state.settings
    return GmailClient(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        redirect_uri=settings.google_redirect_uri,
        token_path=settings.gmail_token_path,
    )


def _onboarding_store(settings: Settings) -> OnboardingStore:
    return OnboardingStore(settings.onboarding_path)


def _profile_store(settings: Settings) -> ProfileStore:
    return ProfileStore(settings.data_dir)


def _agent_reach(request: Request):
    return getattr(request.app.state, "agent_reach", None) or CliAgentReachClient()


def _llm(request: Request):
    existing = getattr(request.app.state, "llm", None)
    if existing is not None:
        return existing
    settings: Settings = request.app.state.settings
    return build_llm(
        settings.llm_provider,
        nvidia_api_key=settings.nvidia_api_key,
        openai_api_key=settings.openai_api_key,
        llm_model=settings.llm_model,
        llm_base_url=settings.llm_base_url,
    )


def _summariser(request: Request):
    existing = getattr(request.app.state, "summariser", None)
    if existing is not None:
        return existing
    settings: Settings = request.app.state.settings
    return build_summariser(
        settings.summariser_provider,
        settings.summariser_model,
        settings.summariser_enabled,
        base_url=settings.summariser_base_url,
    )


@router.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/api/summariser/health")
async def get_summariser_health(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    return await summariser_health(settings.summariser_base_url)


@router.get("/api/bootstrap")
async def bootstrap(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    settings: Settings = request.app.state.settings
    leads = await store.list_all()
    onboarding = _onboarding_store(settings).load()
    profile = _profile_store(settings).load()
    return {
        "leads": [lead.to_dict() for lead in leads],
        "reminders": [],
        "agent_statuses": {},
        "intel_feed": [],
        "onboarding": onboarding.to_dict(),
        "profile": profile.to_dict(),
        "scheduler": scheduler_status(request.app),
        "metrics": {
            "needs_you_count": sum(1 for l in leads if is_apply_ready(l)),
            "applied_this_week": sum(1 for l in leads if l.stage == Stage.APPLIED),
            "in_interview": sum(1 for l in leads if l.stage == Stage.INTERVIEW),
            "awaiting_response": sum(
                1 for l in leads if l.stage in (Stage.APPLIED, Stage.SCREENING)
            ),
            "outreach_sent": await store.count_outreach_sent(),
            "response_rate": 0.0,
        },
    }


@router.get("/api/settings/scheduler")
async def get_scheduler_settings(request: Request) -> dict[str, Any]:
    return scheduler_status(request.app)


@router.patch("/api/settings/scheduler")
async def patch_scheduler_settings(
    body: SchedulerPatch, request: Request
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = _scheduler_store(settings)
    state = store.load()

    if body.match_enabled is not None:
        state.match_enabled = body.match_enabled
    if body.match_interval_hours is not None:
        if body.match_interval_hours not in ALLOWED_INTERVALS:
            raise HTTPException(
                status_code=400,
                detail=f"match_interval_hours must be one of {sorted(ALLOWED_INTERVALS)}",
            )
        state.match_interval_hours = body.match_interval_hours
    if body.email_poll_enabled is not None:
        state.email_poll_enabled = body.email_poll_enabled
    if body.email_poll_interval_minutes is not None:
        if body.email_poll_interval_minutes not in ALLOWED_EMAIL_INTERVALS:
            raise HTTPException(
                status_code=400,
                detail=f"email_poll_interval_minutes must be one of {sorted(ALLOWED_EMAIL_INTERVALS)}",
            )
        state.email_poll_interval_minutes = body.email_poll_interval_minutes
    if body.boards_enabled is not None:
        state.boards_enabled = body.boards_enabled
    if body.boards_interval_hours is not None:
        if body.boards_interval_hours not in ALLOWED_INTERVALS:
            raise HTTPException(
                status_code=400,
                detail=f"boards_interval_hours must be one of {sorted(ALLOWED_INTERVALS)}",
            )
        state.boards_interval_hours = body.boards_interval_hours

    store.save(state)
    configure_match_job(request.app)
    configure_email_poll_job(request.app)
    configure_boards_job(request.app)
    return scheduler_status(request.app)


@router.get("/api/settings/app")
async def get_app_settings(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = _app_settings_store(settings)
    state = store.load()
    data = state.to_dict(mask_secrets=True)
    data["enabled_platforms"] = settings.platforms
    data["web_platform_ids"] = list(WEB_PLATFORM_IDS)
    return data


@router.patch("/api/settings/app")
async def patch_app_settings(body: AppSettingsPatch, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = _app_settings_store(settings)
    state = store.load()

    state.exa_api_key = _apply_secret_patch(state.exa_api_key, body.exa_api_key)
    state.jina_api_key = _apply_secret_patch(state.jina_api_key, body.jina_api_key)
    state.nvidia_api_key = _apply_secret_patch(state.nvidia_api_key, body.nvidia_api_key)
    state.openai_api_key = _apply_secret_patch(state.openai_api_key, body.openai_api_key)

    if body.llm_provider is not None:
        state.llm_provider = body.llm_provider
    if body.llm_model is not None:
        state.llm_model = body.llm_model
    if body.llm_base_url is not None:
        state.llm_base_url = body.llm_base_url
    if body.blocked_companies is not None:
        state.blocked_companies = body.blocked_companies
    if body.summariser_enabled is not None:
        state.summariser_enabled = body.summariser_enabled
    if body.summariser_provider is not None:
        state.summariser_provider = body.summariser_provider
    if body.summariser_model is not None:
        state.summariser_model = body.summariser_model
    if body.summariser_base_url is not None:
        state.summariser_base_url = body.summariser_base_url
    if body.allow_keychain_platforms is not None:
        state.allow_keychain_platforms = body.allow_keychain_platforms
    if body.web_platforms is not None:
        state.web_platforms = {k: bool(v) for k, v in body.web_platforms.items()}
    if body.linkedin_enabled is not None:
        state.linkedin_enabled = body.linkedin_enabled
    if body.twitter_enabled is not None:
        state.twitter_enabled = body.twitter_enabled
    if body.reddit_enabled is not None:
        state.reddit_enabled = body.reddit_enabled
    if body.careers_boards is not None:
        from backend.settings.app_settings import _parse_careers_boards

        state.careers_boards = _parse_careers_boards(body.careers_boards)

    store.save(state)
    effective = _reload_runtime_settings(request)
    data = state.to_dict(mask_secrets=True)
    data["enabled_platforms"] = effective.platforms
    data["web_platform_ids"] = list(WEB_PLATFORM_IDS)
    return data


@router.get("/api/profile")
async def get_profile(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    return _profile_store(settings).load().to_dict()


@router.post("/api/profile/resume")
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = _profile_store(settings)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="empty file")

    filename = file.filename or "resume.txt"
    store.save_resume_file(filename, content)

    text = _extract_resume_text(content, filename)
    profile = await parse_resume_text(text, _llm(request))
    profile.resume_filename = filename
    profile.resume_text = text
    store.save(profile)

    vectors = VectorStore(settings.data_dir)
    api_key = settings.nvidia_api_key
    await vectors.upsert_profile(profile, api_key=api_key)

    onboarding = _onboarding_store(settings).load()
    onboarding.completed = False
    _onboarding_store(settings).save(onboarding)

    return {"ok": True, "profile": profile.to_dict()}


@router.patch("/api/profile")
async def patch_profile(body: ProfilePatch, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    pstore = _profile_store(settings)
    profile = pstore.load()
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    pstore.save(profile)
    return profile.to_dict()


@router.get("/api/leads")
async def list_leads(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    leads = await store.list_all()
    return {"leads": [lead.to_dict() for lead in leads]}


@router.get("/api/leads/{lead_id}")
async def get_lead(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    company = await store.get_company_by_name(lead.company)
    hm = None
    if lead.hiring_manager_id:
        hm = await store.get_hiring_manager(lead.hiring_manager_id)
    email_matches = await store.get_email_matches(lead_id)
    email_draft = await store.get_outreach_draft(lead_id, "email")
    outreach_drafts = await store.list_outreach_drafts(lead_id)
    return {
        "lead": lead.to_dict(),
        "company": company.to_dict() if company else None,
        "hiring_manager": hm.to_dict() if hm else None,
        "email_matches": email_matches,
        "email_draft": email_draft,
        "outreach_drafts": outreach_drafts,
    }


@router.post("/api/leads/from-url")
async def post_lead_from_url(body: FromUrlBody, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    result = await intake_from_url(
        body.url,
        store=store,
        settings=settings,
        profile=profile if profile.is_ready() else None,
    )
    if not result.get("ok"):
        raise HTTPException(
            status_code=422,
            detail={
                "error": result.get("error", "fetch failed"),
                "allow_manual": result.get("allow_manual", True),
            },
        )
    return result


@router.post("/api/leads/manual")
async def post_lead_manual(body: ManualLeadBody, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    result = await intake_manual(
        company=body.company,
        role=body.role,
        jd_raw=body.jd_raw,
        apply_url=body.apply_url,
        source_url=body.source_url,
        store=store,
        settings=settings,
        profile=profile if profile.is_ready() else None,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=422, detail=result.get("error", "intake failed"))
    return result


@router.patch("/api/leads/{lead_id}/stage")
async def patch_stage(lead_id: str, body: StagePatch, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    try:
        stage = Stage(body.stage)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"invalid stage: {body.stage}") from exc
    if stage == Stage.APPLIED:
        lead = await store.get(lead_id)
        if not lead:
            raise HTTPException(status_code=404, detail="lead not found")
        if not lead.application_receipt:
            raise HTTPException(
                status_code=400,
                detail="use POST /api/leads/{id}/apply to mark applied with receipt",
            )
    lead = await store.update_stage(lead_id, stage)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    return {"lead": lead.to_dict()}


@router.post("/api/leads/{lead_id}/apply")
async def post_apply(lead_id: str, body: ApplyBody, request: Request) -> dict[str, Any]:
    if not body.confirmed:
        raise HTTPException(status_code=400, detail="confirmation required")
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")

    from datetime import datetime, timezone

    receipt = {
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
        "apply_url": lead.apply_url or lead.source_url,
        "tailored_resume_pdf": lead.tailored_resume_pdf,
        "cover_note": lead.cover_note,
        "match_score": lead.match_score,
        "user_notes": (body.user_notes or "").strip(),
    }
    updated = await store.record_application(lead_id, receipt)
    if not updated:
        raise HTTPException(status_code=404, detail="lead not found")
    return {"ok": True, "lead": updated.to_dict()}


@router.post("/api/leads/{lead_id}/summarise")
async def post_summarise(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    result = await summarise_lead(lead_id, store=store, summariser=_summariser(request))
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "summarise failed"))
    return result


@router.post("/api/leads/{lead_id}/enrich")
async def post_enrich(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    result = await enrich_lead(
        lead_id,
        store=store,
        client=_agent_reach(request),
        llm=_llm(request),
        force=False,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "enrich failed"))
    return result


@router.post("/api/leads/{lead_id}/tailor-resume")
async def post_tailor_resume(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    settings: Settings = request.app.state.settings
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")

    profile = _profile_store(settings).load()
    if not profile.is_ready():
        raise HTTPException(status_code=400, detail="upload resume first")

    draft = await run_tailor_pipeline(lead=lead, profile=profile, llm=_llm(request))
    updated = await store.update_lead_fields(lead_id, tailor_draft_json=draft)
    return {
        "ok": True,
        "lead": updated.to_dict() if updated else lead.to_dict(),
        "draft": draft,
        "pending": True,
    }


@router.post("/api/leads/{lead_id}/tailor-resume/approve")
async def post_tailor_resume_approve(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    settings: Settings = request.app.state.settings
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    if not lead.tailor_draft:
        raise HTTPException(status_code=400, detail="no pending tailor draft")

    profile = _profile_store(settings).load()
    artifacts = settings.data_dir / "artifacts" / lead_id
    result = await compile_tailor_draft(
        lead=lead,
        profile=profile,
        draft=lead.tailor_draft,
        artifacts_dir=artifacts,
    )
    updated = await store.update_lead_fields(
        lead_id,
        tailored_resume_tex=result.get("tex"),
        tailored_resume_pdf=result.get("pdf_path") or None,
        cover_note=result.get("cover_note"),
        tailor_draft_json=None,
    )
    return {
        "ok": True,
        "lead": updated.to_dict() if updated else lead.to_dict(),
        "compiled": result.get("compiled"),
        "pdf_url": f"/api/leads/{lead_id}/resume.pdf" if result.get("compiled") else None,
    }


@router.post("/api/leads/{lead_id}/tailor-resume/regenerate")
async def post_tailor_resume_regenerate(
    lead_id: str, body: TailorRegenerateBody, request: Request
) -> dict[str, Any]:
    store = request.app.state.store
    settings: Settings = request.app.state.settings
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")

    profile = _profile_store(settings).load()
    if not profile.is_ready():
        raise HTTPException(status_code=400, detail="upload resume first")

    draft = await run_tailor_pipeline(
        lead=lead,
        profile=profile,
        llm=_llm(request),
        user_note=body.user_note,
    )
    updated = await store.update_lead_fields(lead_id, tailor_draft_json=draft)
    return {
        "ok": True,
        "lead": updated.to_dict() if updated else lead.to_dict(),
        "draft": draft,
        "pending": True,
    }


@router.get("/api/leads/{lead_id}/resume.pdf")
async def get_resume_pdf(lead_id: str, request: Request) -> FileResponse:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead or not lead.tailored_resume_pdf:
        raise HTTPException(status_code=404, detail="pdf not found")
    path = Path(lead.tailored_resume_pdf)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="pdf missing on disk")
    return FileResponse(path, media_type="application/pdf", filename=f"{lead.company}-resume.pdf")


@router.post("/api/agents/scrape")
async def scrape(request: Request, body: ScrapeRequest) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    return await scrape_run(
        store=store,
        settings=settings,
        client=_agent_reach(request),
        keywords=body.keywords,
        location=body.location,
        platforms=body.platforms,
        max_results_per_platform=body.max_results_per_platform,
    )


@router.post("/api/agents/match")
async def match_jobs(request: Request, body: MatchRequest) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    return await match_run(
        store=store,
        settings=settings,
        client=_agent_reach(request),
        profile=profile,
        platforms=body.platforms,
        max_results_per_platform=body.max_results_per_platform,
    )


@router.post("/api/agents/boards-scrape")
async def boards_scrape(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    return await boards_run(
        store=store,
        settings=settings,
        profile=profile if profile.is_ready() else None,
    )


@router.post("/api/agents/draft")
async def draft_outreach(body: DraftRequest, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    result = await generate_outreach_drafts(
        lead_id=body.lead_id,
        store=store,
        profile=profile,
        llm=_llm(request),
        draft_types=body.draft_types,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "draft failed"))
    return result


@router.get("/api/outreach/pending")
async def outreach_pending(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    drafts = await store.list_pending_outreach()
    return {"drafts": drafts}


@router.get("/api/leads/{lead_id}/outreach-drafts")
async def list_lead_outreach_drafts(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    drafts = await store.list_outreach_drafts(lead_id)
    return {"drafts": drafts}


@router.patch("/api/leads/{lead_id}/outreach-drafts/{draft_id}")
async def patch_outreach_draft(
    lead_id: str, draft_id: str, body: OutreachDraftPatch, request: Request
) -> dict[str, Any]:
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    draft = await store.update_outreach_draft(draft_id, body.content)
    if not draft or draft.get("lead_id") != lead_id:
        raise HTTPException(status_code=404, detail="draft not found")
    return {"ok": True, "draft": draft}


@router.post("/api/leads/{lead_id}/outreach-drafts/{draft_id}/mark-sent")
async def mark_outreach_sent(lead_id: str, draft_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    lead = await store.get(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="lead not found")
    draft = await store.mark_outreach_draft_sent(draft_id)
    if not draft or draft.get("lead_id") != lead_id:
        raise HTTPException(status_code=404, detail="draft not found")
    return {"ok": True, "draft": draft}


@router.get("/api/signals")
async def list_signals(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    posts = await store.list_feed_posts()
    return {"posts": posts}


@router.post("/api/signals/refresh")
async def refresh_signals(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    return await signals_run(
        store=store,
        settings=settings,
        client=_agent_reach(request),
        profile=profile,
    )


@router.post("/api/signals/{post_id}/dismiss")
async def dismiss_signal(post_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    post = await store.dismiss_feed_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="post not found")
    return {"ok": True, "post": post}


@router.post("/api/signals/{post_id}/save")
async def save_signal(post_id: str, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    result = await save_feed_post_to_pipeline(
        post_id=post_id,
        store=store,
        settings=settings,
        client=_agent_reach(request),
        llm=_llm(request),
        summariser=request.app.state.summariser,
    )
    if not result.get("ok"):
        raise HTTPException(status_code=422, detail=result.get("error", "save failed"))
    return result


@router.get("/api/onboarding/status")
async def onboarding_status(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    return _onboarding_store(settings).load().to_dict()


@router.post("/api/onboarding/install")
async def onboarding_install(request: Request) -> dict[str, Any]:
    return await _agent_reach(request).install()


@router.post("/api/onboarding/doctor")
async def onboarding_doctor(request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    doctor = await _agent_reach(request).doctor()
    store = _onboarding_store(settings)
    state = store.load()
    state.last_doctor = {
        "installed": doctor.installed,
        "channels": [
            {"name": c.name, "healthy": c.healthy, "detail": c.detail}
            for c in doctor.channels
        ],
    }
    state.platforms_ready = [c.name for c in doctor.channels if c.healthy]
    store.save(state)
    return state.last_doctor


@router.post("/api/onboarding/complete")
async def onboarding_complete(
    request: Request, body: OnboardingCompleteBody
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = _onboarding_store(settings)
    state = store.load()
    state.completed = True
    state.skipped_auth = body.skipped_auth
    if body.platforms_ready:
        state.platforms_ready = body.platforms_ready
    store.save(state)
    return state.to_dict()


@router.get("/api/email/status")
async def email_status(request: Request) -> dict[str, Any]:
    gmail = _gmail(request)
    settings: Settings = request.app.state.settings
    return {
        "configured": gmail.is_configured(),
        "connected": gmail.is_connected(),
        "redirect_uri": settings.google_redirect_uri,
    }


@router.get("/oauth/google/start")
async def oauth_google_start(request: Request) -> RedirectResponse:
    gmail = _gmail(request)
    if not gmail.is_configured():
        raise HTTPException(status_code=400, detail="Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env")
    url, _ = gmail.auth_url()
    return RedirectResponse(url)


@router.get("/oauth/google/callback")
async def oauth_google_callback(request: Request, code: str = "", error: str = "") -> dict[str, Any]:
    if error:
        raise HTTPException(status_code=400, detail=error)
    if not code:
        raise HTTPException(status_code=400, detail="missing code")
    gmail = _gmail(request)
    await gmail.exchange_code(code)
    return {"ok": True, "connected": True}


@router.post("/api/email/poll")
async def email_poll(request: Request) -> dict[str, Any]:
    gmail = _gmail(request)
    if not gmail.is_connected():
        raise HTTPException(status_code=400, detail="Gmail not connected")
    store = request.app.state.store
    return await poll_and_classify(gmail=gmail, store=store, llm=_llm(request))


@router.get("/api/email/matches")
async def list_email_matches(request: Request) -> dict[str, Any]:
    store = request.app.state.store
    return {"matches": await store.list_email_matches()}


class EmailReviewBody(BaseModel):
    apply_stage: bool = True


@router.post("/api/email/matches/{match_id}/review")
async def review_email_match(
    match_id: str, body: EmailReviewBody, request: Request
) -> dict[str, Any]:
    store = request.app.state.store
    match = await store.clear_email_match_review(match_id, apply_stage=body.apply_stage)
    if not match:
        raise HTTPException(status_code=404, detail="match not found")
    lead = await store.get(match["lead_id"])
    return {"ok": True, "match": match, "lead": lead.to_dict() if lead else None}


@router.get("/api/leads/{lead_id}/email-thread")
async def get_email_thread(lead_id: str, request: Request) -> dict[str, Any]:
    store = request.app.state.store
    matches = await store.get_email_matches(lead_id)
    draft = await store.get_outreach_draft(lead_id, "email")
    return {"matches": matches, "draft": draft}


@router.post("/api/leads/{lead_id}/draft-email")
async def post_draft_email(lead_id: str, request: Request) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    store = request.app.state.store
    profile = _profile_store(settings).load()
    result = await draft_email_for_lead(
        lead_id=lead_id,
        store=store,
        profile=profile,
        llm=_llm(request),
    )
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "draft failed"))
    return result


def _extract_resume_text(content: bytes, filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        text = _extract_pdf_text(content)
        if _is_usable_resume_text(text):
            return text
        # Scanned/image PDFs — try Jina reader on a temp file URL path isn't available;
        # caller may pass bytes; use heuristic decode only as last resort
        return text
    if lower.endswith(".docx"):
        try:
            import io

            from docx import Document  # type: ignore[import-untyped]

            doc = Document(io.BytesIO(content))
            text = "\n".join(p.text for p in doc.paragraphs)
            if _is_usable_resume_text(text):
                return text
        except Exception:  # noqa: BLE001
            pass
    text = content.decode("utf-8", errors="replace")
    if not _is_usable_resume_text(text):
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from resume. Try .txt or a text-based PDF.",
        )
    return text


def _extract_pdf_text(content: bytes) -> str:
    try:
        import io

        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        parts = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(parts).strip()
    except Exception:  # noqa: BLE001
        return ""


def _is_usable_resume_text(text: str) -> bool:
    cleaned = text.strip()
    if len(cleaned) < 80:
        return False
    if cleaned.startswith("%PDF"):
        return False
    words = len(re.findall(r"[A-Za-z]{2,}", cleaned))
    return words >= 15
