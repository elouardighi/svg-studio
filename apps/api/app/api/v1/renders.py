from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.models import ExportJob, Project, RenderJob, User
from app.db.session import get_db
from app.schemas.story import ExportOut, RenderCreate, RenderOut
from app.services.jobs.runner import submit_render
from app.services.storage.service import get_storage

router = APIRouter(tags=["renders"])

FORMATS = {"mp4", "webm", "gif", "png_sequence"}


def _download_url(job: RenderJob) -> str:
    return f"{settings.public_base_url}/api/v1/renders/{job.id}/download" if job.output_path else ""


def _out(job: RenderJob) -> RenderOut:
    return RenderOut(
        id=job.id, project_id=job.project_id, status=job.status, stage=job.stage,
        progress=job.progress, format=job.format, width=job.width, height=job.height,
        fps=job.fps, duration=job.duration, output_path=job.output_path,
        output_size=job.output_size, error=job.error, cancel_requested=job.cancel_requested,
        created_at=job.created_at, finished_at=job.finished_at, download_url=_download_url(job),
    )


@router.post("/renders", response_model=RenderOut)
def create_render(data: RenderCreate, project_id: str = Query(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise HTTPException(404, "Project not found")
    if data.format not in FORMATS:
        raise HTTPException(422, f"Format must be one of {sorted(FORMATS)}")
    width = min(3840, max(64, data.width or project.width))
    height = min(3840, max(64, data.height or project.height))
    width -= width % 2
    height -= height % 2
    fps = min(60, max(1, data.fps or project.fps))
    job = RenderJob(
        project_id=project.id, user_id=user.id, status="queued", stage="queued",
        format=data.format, width=width, height=height, fps=fps,
        settings={
            "include_narration": data.include_narration,
            "include_music": data.include_music,
            "burn_subtitles": data.burn_subtitles,
            "music_mood": data.music_mood,
            "voice": data.voice,
            "warnings": [],
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    submit_render(job.id)
    return _out(job)


@router.get("/renders", response_model=list[RenderOut])
def list_renders(project_id: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(RenderJob).where(RenderJob.user_id == user.id).order_by(RenderJob.created_at.desc())
    if project_id:
        stmt = stmt.where(RenderJob.project_id == project_id)
    return [_out(j) for j in db.scalars(stmt).all()]


@router.get("/renders/{render_id}", response_model=RenderOut)
def get_render(render_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RenderJob, render_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Render not found")
    return _out(job)


@router.post("/renders/{render_id}/cancel", response_model=RenderOut)
def cancel_render(render_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RenderJob, render_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Render not found")
    if job.status in ("completed", "failed", "cancelled"):
        raise HTTPException(409, f"Render is already {job.status}")
    job.cancel_requested = True
    db.commit()
    db.refresh(job)
    return _out(job)


@router.post("/renders/{render_id}/retry", response_model=RenderOut)
def retry_render(render_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RenderJob, render_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Render not found")
    if job.status not in ("failed", "cancelled", "interrupted"):
        raise HTTPException(409, f"Only failed, cancelled or interrupted renders can be retried (is {job.status})")
    job.status = "queued"
    job.stage = "queued"
    job.progress = 0
    job.error = ""
    job.cancel_requested = False
    job.finished_at = None
    db.commit()
    submit_render(job.id)
    return _out(job)


@router.get("/renders/{render_id}/download")
def download_render(render_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RenderJob, render_id)
    if job is None or job.user_id != user.id or not job.output_path:
        raise HTTPException(404, "Render output not found")
    storage = get_storage()
    path = storage.local_path(job.output_path)
    if path is None:
        return RedirectResponse(storage.url(job.output_path))
    if not path.exists():
        raise HTTPException(404, "Output file missing from storage")
    return FileResponse(path, filename=f"{job.id[:8]}-{job.format and ('render.' + job.format) or 'render'}")


@router.get("/exports", response_model=list[ExportOut])
def list_exports(render_id: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(ExportJob).where(ExportJob.user_id == user.id).order_by(ExportJob.created_at.desc())
    if render_id:
        stmt = stmt.where(ExportJob.render_job_id == render_id)
    return [
        ExportOut(id=e.id, render_job_id=e.render_job_id, kind=e.kind, format=e.format, status=e.status,
                  size_bytes=e.size_bytes, created_at=e.created_at,
                  download_url=f"{settings.public_base_url}/api/v1/exports/{e.id}/download")
        for e in db.scalars(stmt).all()
    ]


@router.get("/exports/{export_id}/download")
def download_export(export_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exp = db.get(ExportJob, export_id)
    if exp is None or exp.user_id != user.id or not exp.path:
        raise HTTPException(404, "Export not found")
    storage = get_storage()
    path = storage.local_path(exp.path)
    if path is None:
        return RedirectResponse(storage.url(exp.path))
    if not path.exists():
        raise HTTPException(404, "Export file missing from storage")
    return FileResponse(path, filename=f"{exp.kind}.{exp.format}")


@router.post("/renders/{render_id}/exports/{kind}", response_model=ExportOut)
def create_export(render_id: str, kind: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Create an extra export from an existing render (asset pack, script, SRT)."""
    job = db.get(RenderJob, render_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Render not found")
    existing = db.scalar(select(ExportJob).where(ExportJob.render_job_id == job.id, ExportJob.kind == kind))
    if existing is None:
        raise HTTPException(404, "That export was not produced by this render")
    return ExportOut(
        id=existing.id, render_job_id=existing.render_job_id, kind=existing.kind, format=existing.format,
        status=existing.status, size_bytes=existing.size_bytes, created_at=existing.created_at,
        download_url=f"{settings.public_base_url}/api/v1/exports/{existing.id}/download",
    )
