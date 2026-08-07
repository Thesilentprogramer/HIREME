from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI

from backend.pipeline.match_run import match_run
from backend.profile.store import ProfileStore
from backend.settings.store import SchedulerSettingsStore, utc_now_iso

logger = logging.getLogger(__name__)

JOB_ID = "scheduled_match"


async def run_scheduled_match(app: FastAPI) -> None:
    settings = app.state.settings
    store = app.state.store
    sched_store = SchedulerSettingsStore(settings.scheduler_path)
    state = sched_store.load()

    if not state.match_enabled:
        return

    profile = ProfileStore(settings.data_dir).load()
    if not profile.is_ready():
        state.last_match_run_at = utc_now_iso()
        state.last_match_result = {
            "accepted": 0,
            "rejected": 0,
            "duplicates": 0,
            "error": "upload resume first",
        }
        sched_store.save(state)
        return

    try:
        result: dict[str, Any] = await match_run(
            store=store,
            settings=settings,
            client=app.state.agent_reach,
            profile=profile,
        )
        state.last_match_run_at = utc_now_iso()
        state.last_match_result = {
            "accepted": result.get("accepted", 0),
            "rejected": result.get("rejected", 0),
            "duplicates": result.get("duplicates", 0),
            "error": result.get("error"),
        }
        sched_store.save(state)
        logger.info(
            "scheduled match: accepted=%s rejected=%s",
            state.last_match_result["accepted"],
            state.last_match_result["rejected"],
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("scheduled match failed")
        state.last_match_run_at = utc_now_iso()
        state.last_match_result = {
            "accepted": 0,
            "rejected": 0,
            "duplicates": 0,
            "error": str(exc),
        }
        sched_store.save(state)
