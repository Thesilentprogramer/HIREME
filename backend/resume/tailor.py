from __future__ import annotations

import asyncio
import json
import re
import shutil
from pathlib import Path
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.domain import Lead
from backend.profile.models import UserProfile

TEMPLATE_PATH = Path(__file__).parent / "templates" / "base.tex"

TAILOR_PROMPT = """Rewrite these resume bullets to better match the job description.
Keep facts truthful. Never invent skills or experience not in the profile.
Return ONLY a JSON object:
{"summary": "...", "skills": ["..."], "experience": ["bullet", ...], "cover_note": "2-3 sentence note"}
"""

REVIEW_PROMPT = """You are a resume reviewer. Critique the draft against the job description and candidate profile.
Never suggest fabricating skills. Return ONLY JSON:
{"strengths": ["..."], "gaps": ["..."], "suggestions": ["specific improvement", ...]}
"""

REVISE_PROMPT = """Revise the resume draft using the reviewer feedback. Keep facts truthful.
Return ONLY the same JSON shape as the original draft:
{"summary": "...", "skills": ["..."], "experience": ["bullet", ...], "cover_note": "..."}
"""


def _profile_context(profile: UserProfile) -> dict[str, Any]:
    ctx = profile.to_dict()
    ctx["resume_text"] = profile.resume_text[:8000]
    return ctx


def _jd_text(lead: Lead) -> str:
    return (lead.jd_summary or lead.jd_raw)[:6000]


def _fallback_draft(profile: dict[str, Any], lead: Lead) -> dict[str, Any]:
    return {
        "summary": profile.get("summary", ""),
        "skills": profile.get("skills", []),
        "experience": profile.get("experience_bullets", []),
        "cover_note": f"Interested in the {lead.role} role at {lead.company}.",
    }


def _normalize_draft(data: dict[str, Any] | None, profile: dict[str, Any], lead: Lead) -> dict[str, Any]:
    if not isinstance(data, dict):
        return _fallback_draft(profile, lead)
    return {
        "summary": str(data.get("summary") or profile.get("summary", "")),
        "skills": list(data.get("skills") or profile.get("skills", [])),
        "experience": list(data.get("experience") or profile.get("experience_bullets", [])),
        "cover_note": str(
            data.get("cover_note")
            or f"Interested in the {lead.role} role at {lead.company}."
        ),
    }


def _normalize_review(data: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {"strengths": [], "gaps": [], "suggestions": []}
    return {
        "strengths": list(data.get("strengths") or []),
        "gaps": list(data.get("gaps") or []),
        "suggestions": list(data.get("suggestions") or []),
    }


async def draft_tailor_content(
    *,
    lead: Lead,
    profile: UserProfile,
    llm: LlmPort,
    user_note: str | None = None,
) -> dict[str, Any]:
    profile_ctx = _profile_context(profile)
    jd = _jd_text(lead)
    note = f"\n\nUser guidance: {user_note}" if user_note else ""
    try:
        data = await llm.complete_json(
            "Output JSON only.",
            f"{TAILOR_PROMPT}{note}\n\nProfile:\n{profile_ctx}\n\nJob: {lead.role} at {lead.company}\n\nJD:\n{jd}",
        )
        return _normalize_draft(data if isinstance(data, dict) else None, profile_ctx, lead)
    except Exception:  # noqa: BLE001
        return _fallback_draft(profile_ctx, lead)


async def review_tailor_content(
    *,
    lead: Lead,
    profile: UserProfile,
    draft: dict[str, Any],
    llm: LlmPort,
) -> dict[str, Any]:
    profile_ctx = _profile_context(profile)
    jd = _jd_text(lead)
    try:
        data = await llm.complete_json(
            "Output JSON only.",
            f"{REVIEW_PROMPT}\n\nProfile:\n{profile_ctx}\n\nJob: {lead.role} at {lead.company}\n\nJD:\n{jd}\n\nDraft:\n{json.dumps(draft)}",
        )
        return _normalize_review(data if isinstance(data, dict) else None)
    except Exception:  # noqa: BLE001
        return {"strengths": [], "gaps": [], "suggestions": []}


async def revise_from_review(
    *,
    lead: Lead,
    profile: UserProfile,
    draft: dict[str, Any],
    review: dict[str, Any],
    llm: LlmPort,
    user_note: str | None = None,
) -> dict[str, Any]:
    profile_ctx = _profile_context(profile)
    jd = _jd_text(lead)
    note = f"\n\nUser guidance: {user_note}" if user_note else ""
    try:
        data = await llm.complete_json(
            "Output JSON only.",
            f"{REVISE_PROMPT}{note}\n\nProfile:\n{profile_ctx}\n\nJob: {lead.role} at {lead.company}\n\nJD:\n{jd}\n\nDraft:\n{json.dumps(draft)}\n\nReview:\n{json.dumps(review)}",
        )
        return _normalize_draft(data if isinstance(data, dict) else None, profile_ctx, lead)
    except Exception:  # noqa: BLE001
        return draft


async def run_tailor_pipeline(
    *,
    lead: Lead,
    profile: UserProfile,
    llm: LlmPort,
    user_note: str | None = None,
) -> dict[str, Any]:
    """Drafter → reviewer → revise. Returns pending draft (no PDF)."""
    draft = await draft_tailor_content(lead=lead, profile=profile, llm=llm, user_note=user_note)
    review = await review_tailor_content(lead=lead, profile=profile, draft=draft, llm=llm)
    revised = await revise_from_review(
        lead=lead,
        profile=profile,
        draft=draft,
        review=review,
        llm=llm,
        user_note=user_note,
    )
    return {
        "summary": revised["summary"],
        "skills": revised["skills"],
        "experience": revised["experience"],
        "cover_note": revised["cover_note"],
        "review": review,
    }


def build_tex_from_draft(
    *,
    lead: Lead,
    profile: UserProfile,
    draft: dict[str, Any],
) -> str:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    replacements = {
        "NAME": _latex_escape(profile.name or "Candidate"),
        "EMAIL": _latex_escape(profile.email or ""),
        "PHONE": _latex_escape(profile.phone or ""),
        "LOCATION": _latex_escape(
            ", ".join(profile.locations) if profile.locations else (lead.location or "Remote")
        ),
        "SUMMARY": _latex_escape(draft.get("summary") or profile.summary),
        "SKILLS": _latex_escape(", ".join(draft.get("skills") or profile.skills)),
        "EXPERIENCE": _latex_items(draft.get("experience") or profile.experience_bullets),
        "EDUCATION": _latex_items(profile.education),
        "ROLE": _latex_escape(lead.role),
        "COMPANY": _latex_escape(lead.company),
    }
    tex = template
    for key, val in replacements.items():
        tex = tex.replace(f"{{{{{key}}}}}", val)
    return tex


async def compile_tailor_draft(
    *,
    lead: Lead,
    profile: UserProfile,
    draft: dict[str, Any],
    artifacts_dir: Path,
) -> dict[str, str | bool]:
    tex = build_tex_from_draft(lead=lead, profile=profile, draft=draft)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    tex_path = artifacts_dir / f"{lead.id}.tex"
    pdf_path = artifacts_dir / f"{lead.id}.pdf"
    tex_path.write_text(tex, encoding="utf-8")
    compiled = await _compile_pdf(tex_path, pdf_path)
    return {
        "tex_path": str(tex_path),
        "pdf_path": str(pdf_path) if compiled else "",
        "tex": tex,
        "cover_note": str(draft.get("cover_note") or ""),
        "compiled": compiled,
    }


# Backward-compatible name for callers expecting full compile in one shot.
async def tailor_resume(
    *,
    lead: Lead,
    profile: UserProfile,
    llm: LlmPort,
    artifacts_dir: Path,
) -> dict[str, str | bool]:
    draft = await run_tailor_pipeline(lead=lead, profile=profile, llm=llm)
    return await compile_tailor_draft(
        lead=lead, profile=profile, draft=draft, artifacts_dir=artifacts_dir
    )


def _latex_escape(text: str) -> str:
    for ch in ("\\", "&", "%", "$", "#", "_", "{", "}"):
        text = text.replace(ch, f"\\{ch}")
    return text


def _latex_items(items: list[str]) -> str:
    if not items:
        return "—"
    lines = "\n".join(f"  \\item {_latex_escape(i)}" for i in items[:12])
    return f"\\begin{{itemize}}\n{lines}\n\\end{{itemize}}"


async def _compile_pdf(tex_path: Path, pdf_path: Path) -> bool:
    latexmk = shutil.which("latexmk")
    pdflatex = shutil.which("pdflatex")
    if not latexmk and not pdflatex:
        return False

    cwd = tex_path.parent
    if latexmk:
        cmd = [latexmk, "-pdf", "-interaction=nonstopmode", "-output-directory", str(cwd), str(tex_path)]
    else:
        cmd = [pdflatex, "-interaction=nonstopmode", "-output-directory", str(cwd), str(tex_path)]

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(cwd),
    )
    await proc.communicate()
    built = cwd / f"{tex_path.stem}.pdf"
    if built.exists():
        if built != pdf_path:
            built.replace(pdf_path)
        return True
    return False
