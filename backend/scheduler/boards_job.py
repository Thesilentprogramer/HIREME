from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI

from backend.settings.store import SchedulerSettingsStore, utc_now_iso

logger = logging.getLogger(__name__)

BOARDS_JOB_ID = "scheduled_boards_scrape"


async def run_scheduled_boards(app: FastAPI) -> None:
    settings = app.state.settings
    sched_store = SchedulerSettingsStore(settings.scheduler_path)
    state = sched_store.load()

    if not state.boards_enabled:
        return

    try:
        from backend.pipeline.boards_run import boards_run

        result: dict[str, Any] = await boards_run(
            store=app.state.store,
            settings=settings,
        )
        state.last_boards_run_at = utc_now_iso()
        state.last_boards_result = {
            "accepted": result.get("accepted", 0),
            "rejected": result.get("rejected", 0),
            "duplicates": result.get("duplicates", 0),
            "boards": result.get("boards_polled", 0),
            "error": result.get("error"),
        }
        sched_store.save(state)
        logger.info("scheduled boards: accepted=%s", state.last_boards_result["accepted"])
    except Exception as exc:  # noqa: BLE001
        logger.exception("scheduled boards failed")
        state.last_boards_run_at = utc_now_iso()
        state.last_boards_result = {"error": str(exc), "accepted": 0}
        sched_store.save(state)
