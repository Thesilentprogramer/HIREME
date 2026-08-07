from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from fastapi import FastAPI

from backend.scheduler.email_job import EMAIL_JOB_ID, run_scheduled_email_poll
from backend.scheduler.match_job import JOB_ID, run_scheduled_match
from backend.settings.store import SchedulerSettingsStore

_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler | None:
    return _scheduler


def start_scheduler(app: FastAPI) -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler()
    app.state.scheduler = _scheduler
    configure_match_job(app)
    configure_email_poll_job(app)
    configure_boards_job(app)
    _scheduler.start()
    return _scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def configure_match_job(app: FastAPI) -> None:
    if _scheduler is None:
        return
    settings = app.state.settings
    state = SchedulerSettingsStore(settings.scheduler_path).load()

    existing = _scheduler.get_job(JOB_ID)
    if existing:
        _scheduler.remove_job(JOB_ID)

    if not state.match_enabled:
        return

    _scheduler.add_job(
        run_scheduled_match,
        trigger=IntervalTrigger(hours=state.match_interval_hours),
        args=[app],
        id=JOB_ID,
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )


def configure_email_poll_job(app: FastAPI) -> None:
    if _scheduler is None:
        return
    settings = app.state.settings
    state = SchedulerSettingsStore(settings.scheduler_path).load()

    existing = _scheduler.get_job(EMAIL_JOB_ID)
    if existing:
        _scheduler.remove_job(EMAIL_JOB_ID)

    if not state.email_poll_enabled:
        return

    _scheduler.add_job(
        run_scheduled_email_poll,
        trigger=IntervalTrigger(minutes=state.email_poll_interval_minutes),
        args=[app],
        id=EMAIL_JOB_ID,
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )


def configure_boards_job(app: FastAPI) -> None:
    """Greenhouse boards scrape — wired when boards_run exists."""
    if _scheduler is None:
        return
    from backend.scheduler.boards_job import BOARDS_JOB_ID, run_scheduled_boards

    settings = app.state.settings
    state = SchedulerSettingsStore(settings.scheduler_path).load()

    existing = _scheduler.get_job(BOARDS_JOB_ID)
    if existing:
        _scheduler.remove_job(BOARDS_JOB_ID)

    if not state.boards_enabled:
        return

    _scheduler.add_job(
        run_scheduled_boards,
        trigger=IntervalTrigger(hours=state.boards_interval_hours),
        args=[app],
        id=BOARDS_JOB_ID,
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )


def scheduler_status(app: FastAPI) -> dict[str, Any]:
    settings = app.state.settings
    state = SchedulerSettingsStore(settings.scheduler_path).load()
    next_run: str | None = None
    next_email: str | None = None
    next_boards: str | None = None
    if _scheduler is not None:
        job = _scheduler.get_job(JOB_ID)
        if job and job.next_run_time:
            next_run = job.next_run_time.astimezone(timezone.utc).isoformat()
        email_job = _scheduler.get_job(EMAIL_JOB_ID)
        if email_job and email_job.next_run_time:
            next_email = email_job.next_run_time.astimezone(timezone.utc).isoformat()
        try:
            from backend.scheduler.boards_job import BOARDS_JOB_ID

            boards_job = _scheduler.get_job(BOARDS_JOB_ID)
            if boards_job and boards_job.next_run_time:
                next_boards = boards_job.next_run_time.astimezone(timezone.utc).isoformat()
        except ImportError:
            pass
    return {
        **state.to_dict(),
        "next_match_run_at": next_run,
        "next_email_poll_at": next_email,
        "next_boards_run_at": next_boards,
    }
