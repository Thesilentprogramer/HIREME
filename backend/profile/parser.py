from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from backend.agents.llm_port import LlmPort
from backend.profile.models import UserProfile

PARSE_PROMPT = """Extract structured job-search profile from this resume.
Return ONLY valid JSON with keys:
name, email, phone, summary, skills (array), roles (array of target job titles),
keywords (array), locations (array), years_experience (int or null),
education (array of strings), experience_bullets (array of achievement bullets).

Resume:
"""


async def parse_resume_text(text: str, llm: LlmPort) -> UserProfile:
    cleaned = text.strip()
    if not cleaned:
        return UserProfile()

    heuristic = _heuristic_parse(cleaned)
    try:
        data = await llm.complete_json(
            "You extract resume data. Output JSON only, no markdown.",
            f"{PARSE_PROMPT}{cleaned[:12000]}",
        )
        if data:
            merged = {**heuristic.to_dict(), **data, "resume_text": cleaned}
            # Don't let empty LLM arrays wipe heuristic extractions
            for key in ("skills", "roles", "keywords", "locations", "education", "experience_bullets"):
                if not merged.get(key) and heuristic.to_dict().get(key):
                    merged[key] = heuristic.to_dict()[key]
            if not merged.get("name"):
                merged["name"] = heuristic.name
            if not merged.get("summary"):
                merged["summary"] = heuristic.summary if isinstance(heuristic.summary, str) else ""
            profile = UserProfile.from_dict(merged)
            profile.parsed_at = datetime.now(timezone.utc).isoformat()
            return profile
    except Exception:  # noqa: BLE001
        pass

    heuristic.resume_text = cleaned
    heuristic.parsed_at = datetime.now(timezone.utc).isoformat()
    return heuristic


def _heuristic_parse(text: str) -> UserProfile:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    name = lines[0] if lines else ""
    email_match = re.search(r"[\w.+-]+@[\w.-]+\.\w+", text)
    phone_match = re.search(r"\+?[\d\s().-]{10,}", text)

    skills_section = _section_after(text, ["skills", "technical skills", "technologies"])
    roles = _guess_roles(text)
    keywords = list({*skills_section, *roles})[:30]

    return UserProfile(
        name=name,
        email=email_match.group(0) if email_match else "",
        phone=phone_match.group(0).strip() if phone_match else "",
        summary=_section_after(text, ["summary", "profile", "objective"])[:600],
        skills=skills_section,
        roles=roles,
        keywords=keywords,
        locations=_guess_locations(text),
        experience_bullets=_bullet_lines(text),
        education=_section_lines(text, ["education"]),
    )


def _section_after(text: str, headers: list[str]) -> list[str]:
    lower = text.lower()
    for h in headers:
        idx = lower.find(h)
        if idx == -1:
            continue
        chunk = text[idx : idx + 800]
        items = re.findall(r"[•\-–]\s*(.+)", chunk)
        if items:
            return [i.strip() for i in items[:20]]
        comma = re.findall(r"\b[A-Za-z+#.]{2,}\b", chunk)
        return comma[:25]
    return []


def _section_lines(text: str, headers: list[str]) -> list[str]:
    lower = text.lower()
    for h in headers:
        idx = lower.find(h)
        if idx == -1:
            continue
        chunk = text[idx : idx + 600]
        return [ln.strip() for ln in chunk.splitlines()[1:6] if ln.strip()]
    return []


def _bullet_lines(text: str) -> list[str]:
    return [m.strip() for m in re.findall(r"^[•\-–]\s*(.+)$", text, re.MULTILINE)][:15]


def _guess_roles(text: str) -> list[str]:
    titles = re.findall(
        r"(Software Engineer|Backend Engineer|Frontend Engineer|Full[- ]?Stack|"
        r"SDE[- ]?\d*|Data Engineer|DevOps|SRE|Product Manager|ML Engineer)",
        text,
        re.IGNORECASE,
    )
    return list(dict.fromkeys(t.strip() for t in titles))[:5] or ["Software Engineer"]


def _guess_locations(text: str) -> list[str]:
    locs = re.findall(
        r"\b(Bangalore|Bengaluru|Mumbai|Delhi|Hyderabad|Pune|Chennai|Remote|India)\b",
        text,
        re.IGNORECASE,
    )
    return list(dict.fromkeys(l.title() for l in locs))[:5] or ["Remote"]


def _extract_json(raw: str) -> dict[str, Any] | None:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
