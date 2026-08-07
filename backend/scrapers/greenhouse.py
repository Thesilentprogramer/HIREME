from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

GREENHOUSE_API = "https://boards-api.greenhouse.io/v1/boards"


async def fetch_board_jobs(token: str, *, label: str | None = None) -> list[dict[str, Any]]:
    """Fetch open jobs from Greenhouse public boards API (no auth)."""
    token = token.strip().rstrip("/")
    if not token:
        return []
    url = f"{GREENHOUSE_API}/{token}/jobs"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url, params={"content": "true"})
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("greenhouse fetch %s failed: %s", token, exc)
        return []

    jobs = data.get("jobs") if isinstance(data, dict) else data
    if not isinstance(jobs, list):
        return []

    company = label or token.replace("-", " ").title()
    normalized: list[dict[str, Any]] = []
    for job in jobs:
        if not isinstance(job, dict):
            continue
        job_id = job.get("id")
        title = str(job.get("title") or "Role")
        abs_url = str(job.get("absolute_url") or "")
        if not abs_url and job_id:
            abs_url = f"https://boards.greenhouse.io/{token}/jobs/{job_id}"
        if not abs_url:
            continue
        content = ""
        if isinstance(job.get("content"), str):
            content = job["content"]
        loc = ""
        if isinstance(job.get("location"), dict):
            loc = str(job["location"].get("name") or "")
        departments = job.get("departments") or []
        dept = ""
        if departments and isinstance(departments[0], dict):
            dept = str(departments[0].get("name") or "")

        jd = content or f"{title} at {company}. {dept} {loc}".strip()
        normalized.append(
            {
                "company": company,
                "role": title,
                "source_platform": "greenhouse",
                "source_url": abs_url,
                "apply_url": abs_url,
                "jd_raw": jd,
                "location": loc or None,
                "remote": "remote" in (loc or "").lower(),
                "external_job_id": str(job_id) if job_id is not None else None,
                "board_token": token,
            }
        )
    return normalized
