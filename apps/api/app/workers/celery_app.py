"""Optional Celery worker. Only used when JOB_RUNNER=celery and Redis is available."""
from __future__ import annotations

from app.core.config import settings

try:
    from celery import Celery
except ImportError:  # pragma: no cover - celery is optional
    Celery = None  # type: ignore[assignment]

celery_app = None
render_job_task = None

if Celery is not None:
    celery_app = Celery(
        "svgstudio",
        broker=settings.redis_url or "redis://localhost:6379/0",
        backend=settings.redis_url or "redis://localhost:6379/0",
    )
    celery_app.conf.task_track_started = True

    @celery_app.task(name="render_project")
    def render_job_task(job_id: str) -> str:
        from app.services.render.pipeline import RenderPipeline

        RenderPipeline(job_id).run()
        return job_id
