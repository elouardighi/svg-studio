"""Background render execution.

Default: an in-process thread pool (works with zero infrastructure).
Production option: Celery workers via JOB_RUNNER=celery + REDIS_URL.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import RenderJob
from app.services.render.pipeline import RenderPipeline

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=max(1, settings.render_concurrency), thread_name_prefix="render")


def _run(job_id: str) -> None:
    RenderPipeline(job_id).run()


def submit_render(job_id: str) -> str:
    if settings.job_runner == "celery":
        try:
            from app.workers.celery_app import render_job_task

            render_job_task.delay(job_id)
            return "celery"
        except Exception:  # noqa: BLE001 - fall back to inline execution
            logger.exception("Celery dispatch failed; running inline")
    _executor.submit(_run, job_id)
    return "inline"


def recover_interrupted_jobs(db: Session) -> int:
    """Mark jobs left running by a previous process as interrupted (retry resumes them)."""
    jobs = db.query(RenderJob).filter(RenderJob.status.in_(["queued", "rendering", "encoding"])).all()
    for job in jobs:
        job.status = "interrupted"
        job.stage = "interrupted"
        job.error = "The server restarted while this render was running. Retry to resume from cached segments."
    db.commit()
    return len(jobs)


def shutdown() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)
