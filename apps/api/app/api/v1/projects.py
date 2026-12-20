import copy

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.db.models import Project, Scene, Series, User
from app.db.session import get_db
from app.schemas.project import (
    ProjectCreate,
    ProjectDetail,
    ProjectOut,
    ProjectUpdate,
)
from app.schemas.story import (
    GenerateStoryIn,
    PlanUpdate,
    ProjectChatIn,
    ProjectChatOut,
    StoryResultOut,
)
from app.services.ai.manager import NoProviderConfigured
from app.services.story.engine import (
    aspect_size,
    build_scene_rows,
    check_consistency,
    generate_story,
    project_chat,
)
from app.services.svg.compiler import compile_scene_svg
from app.services.svg.tokens import palette_for
from app.schemas.story import StoryPlan

router = APIRouter(prefix="/projects", tags=["projects"])


def _stats(db: Session, project_id: str) -> tuple[int, float]:
    scenes = db.scalars(select(Scene).where(Scene.project_id == project_id)).all()
    return len(scenes), round(sum(s.duration for s in scenes), 2)


def _detail(db: Session, project: Project) -> ProjectDetail:
    count, duration = _stats(db, project.id)
    data = ProjectOut.model_validate(project).model_dump()
    return ProjectDetail(**data, plan=project.plan or {}, script=project.script or {}, scene_count=count, total_duration=duration)


@router.get("", response_model=list[ProjectOut])
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc())).all()


@router.post("", response_model=ProjectDetail, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    width, height = aspect_size(data.aspect, data.width, data.height)
    series = db.get(Series, data.series_id) if data.series_id else None
    if data.series_id and (series is None or series.user_id != user.id):
        raise HTTPException(404, "Series not found")
    palette = palette_for(data.style, series.palette if series else None)
    project = Project(
        user_id=user.id,
        title=data.title,
        description=data.description,
        story_type=data.story_type,
        style=data.style,
        aspect=data.aspect,
        width=width,
        height=height,
        fps=max(1, min(60, data.fps)),
        brief=data.brief,
        palette=palette,
        series_id=data.series_id,
        allow_cloud_ai=data.allow_cloud_ai,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _detail(db, project)


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _detail(db, owned(db, Project, project_id, user))


@router.patch("/{project_id}", response_model=ProjectDetail)
def update_project(project_id: str, data: ProjectUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        if key in ("width", "height") and value % 2:
            value -= value % 2
        setattr(project, key, value)
    if data.aspect and not (data.width or data.height):
        project.width, project.height = aspect_size(data.aspect)
    db.commit()
    db.refresh(project)
    return _detail(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/duplicate", response_model=ProjectDetail)
def duplicate_project(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    source = owned(db, Project, project_id, user)
    dup = Project(
        user_id=user.id, series_id=source.series_id, title=f"{source.title} (copy)",
        description=source.description, story_type=source.story_type, style=source.style,
        aspect=source.aspect, width=source.width, height=source.height, fps=source.fps,
        status=source.status, brief=source.brief, plan=copy.deepcopy(source.plan or {}),
        script=copy.deepcopy(source.script or {}), palette=copy.deepcopy(source.palette or {}),
        allow_cloud_ai=source.allow_cloud_ai,
    )
    db.add(dup)
    db.flush()
    scenes = db.scalars(select(Scene).where(Scene.project_id == source.id).order_by(Scene.order_index)).all()
    for scene in scenes:
        db.add(Scene(
            project_id=dup.id, order_index=scene.order_index, type=scene.type, title=scene.title,
            duration=scene.duration, narration=scene.narration, on_screen_text=scene.on_screen_text,
            mood=scene.mood, visual_description=scene.visual_description,
            document=copy.deepcopy(scene.document), animation=copy.deepcopy(scene.animation),
            transition=copy.deepcopy(scene.transition), status=scene.status,
            generation_meta=copy.deepcopy(scene.generation_meta),
        ))
    db.commit()
    db.refresh(dup)
    return _detail(db, dup)


@router.get("/{project_id}/scenes")
def list_scenes(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    scenes = db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.order_index)).all()
    return scenes


@router.post("/{project_id}/generate", response_model=StoryResultOut)
def generate(project_id: str, data: GenerateStoryIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned(db, Project, project_id, user)
    data.project_id = project_id
    project, result = generate_story(db, user, data)
    return StoryResultOut(
        project_id=project.id, plan=result.plan.model_dump(), engine=result.engine,
        provider=result.provider, model=result.model, warnings=result.warnings,
    )


@router.post("/{project_id}/plan/apply", response_model=ProjectDetail)
def apply_plan(project_id: str, data: PlanUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    try:
        plan = StoryPlan.model_validate(data.plan)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"Invalid plan: {str(exc)[:500]}")
    db.query(Scene).filter(Scene.project_id == project.id).delete()
    build_scene_rows(db, project, plan, engine="manual")
    project.plan = plan.model_dump()
    db.commit()
    db.refresh(project)
    return _detail(db, project)


@router.post("/{project_id}/chat", response_model=ProjectChatOut)
def chat_with_project(project_id: str, data: ProjectChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    reply, engine = project_chat(db, user, project, data.message)
    return ProjectChatOut(reply=reply, engine=engine)


@router.post("/{project_id}/consistency")
def consistency(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    return check_consistency(db, user, project)


@router.get("/{project_id}/preview")
def preview_frame(
    project_id: str,
    scene_id: str = Query(...),
    t: float = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owned(db, Project, project_id, user)
    scene = db.get(Scene, scene_id)
    if scene is None or scene.project_id != project_id:
        raise HTTPException(404, "Scene not found")
    tracks = (scene.animation or {}).get("tracks") or []
    svg = compile_scene_svg(scene.document or {}, tracks, min(t, scene.duration))
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/{project_id}/bundle")
def export_bundle(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = owned(db, Project, project_id, user)
    scenes = db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.order_index)).all()
    return {
        "format": "svg-studio-project/1",
        "project": {
            "title": project.title, "description": project.description, "story_type": project.story_type,
            "style": project.style, "aspect": project.aspect, "width": project.width, "height": project.height,
            "fps": project.fps, "brief": project.brief, "plan": project.plan, "script": project.script,
            "palette": project.palette, "series_id": project.series_id,
        },
        "scenes": [
            {"order": s.order_index, "type": s.type, "title": s.title, "duration": s.duration,
             "narration": s.narration, "on_screen_text": s.on_screen_text, "mood": s.mood,
             "visual_description": s.visual_description, "document": s.document,
             "animation": s.animation, "transition": s.transition}
            for s in scenes
        ],
    }


@router.post("/restore")
def restore_bundle(bundle: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if bundle.get("format") != "svg-studio-project/1" or "project" not in bundle:
        raise HTTPException(422, "Not an SVG Studio project bundle")
    p = bundle["project"]
    project = Project(
        user_id=user.id, title=(p.get("title") or "Restored project") + " (restored)",
        description=p.get("description", ""), story_type=p.get("story_type", "personal_story"),
        style=p.get("style", "dreamy"), aspect=p.get("aspect", "16:9"),
        width=int(p.get("width") or 1920), height=int(p.get("height") or 1080),
        fps=int(p.get("fps") or 30), status="ready", brief=p.get("brief", ""),
        plan=p.get("plan") or {}, script=p.get("script") or {}, palette=p.get("palette") or {},
    )
    db.add(project)
    db.flush()
    for i, s in enumerate(bundle.get("scenes") or []):
        db.add(Scene(
            project_id=project.id, order_index=int(s.get("order", i)), type=s.get("type", "text_card"),
            title=s.get("title", ""), duration=float(s.get("duration") or 5), narration=s.get("narration", ""),
            on_screen_text=s.get("on_screen_text", ""), mood=s.get("mood", "calm"),
            visual_description=s.get("visual_description", ""), document=s.get("document") or {},
            animation=s.get("animation") or {}, transition=s.get("transition") or {},
        ))
    db.commit()
    db.refresh(project)
    return _detail(db, project)
