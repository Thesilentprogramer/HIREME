from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI

from backend.email.poll import poll_and_classify
from backend.settings.store import SchedulerSettingsStore, utc_now_iso

logger = logging.getLogger(__name__)

EMAIL_JOB_ID = "scheduled_email_poll"


async def run_scheduled_email_poll(app: FastAPI) -> None:
    settings = app.state.settings
    sched_store = SchedulerSettingsStore(settings.scheduler_path)
    state = sched_store.load()

    if not state.email_poll_enabled:
        return

    gmail = getattr(app.state, "gmail", None)
    if gmail is None:
        from backend.email.gmail import GmailClient

        gmail = GmailClient(settings)
        app.state.gmail = gmail

    if not gmail.is_connected():
        state.last_email_poll_at = utc_now_iso()
        state.last_email_poll_result = {"error": "gmail not connected", "matched": 0}
        sched_store.save(state)
        return

    try:
        result: dict[str, Any] = await poll_and_classify(
            gmail=gmail,
            store=app.state.store,
            llm=app.state.llm,
        )
        state.last_email_poll_at = utc_now_iso()
        state.last_email_poll_result = {
            "polled": result.get("polled", 0),
            "matched": result.get("matched", 0),
            "needs_review": result.get("needs_review", 0),
            "skipped_duplicates": result.get("skipped_duplicates", 0),
        }
        sched_store.save(state)
        logger.info(
            "scheduled email poll: matched=%s review=%s",
            state.last_email_poll_result["matched"],
            state.last_email_poll_result["needs_review"],
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("scheduled email poll failed")
        state.last_email_poll_at = utc_now_iso()
        state.last_email_poll_result = {"error": str(exc), "matched": 0}
        sched_store.save(state)
