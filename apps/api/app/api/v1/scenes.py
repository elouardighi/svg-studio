import copy
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import Project, Scene, User
from app.db.session import get_db
from app.schemas.creative import SceneCreate, SceneOut, SceneReorder, SceneSplit, SceneUpdate
from app.schemas.story import SceneRegenerateIn, StoryPlan
from app.services.ai.manager import NoProviderConfigured
from app.services.ai.base import AIProviderError
from app.services.story.engine import build_scene_rows, generate_accent_svg, regenerate_scene
from app.services.svg.compiler import compile_scene_svg

router = APIRouter(prefix="/scenes", tags=["scenes"])


def _scene_owned(db: Session, scene_id: str, user: User) -> tuple[Scene, Project]:
    scene = db.get(Scene, scene_id)
    if scene is None:
        raise HTTPException(404, "Scene not found")
    project = db.get(Project, scene.project_id)
    if project is None or project.user_id != user.id:
        raise HTTPException(404, "Scene not found")
    return scene, project


def _reindex(db: Session, project_id: str) -> None:
    scenes = db.scalars(select(Scene).where(Scene.project_id == project_id).order_by(Scene.order_index)).all()
    for i, scene in enumerate(scenes):
        scene.order_index = i
    db.commit()


def _shift_tracks(tracks: list[dict], offset: float) -> list[dict]:
    shifted = []
    for track in tracks or []:
        frames = []
        for kf in track.get("keyframes", []):
            t = round(float(kf.get("t", 0)) - offset, 3)
            if t >= 0:
                frames.append({**kf, "t": t})
        if frames:
            shifted.append({**track, "keyframes": frames})
    return shifted


@router.post("/by-project/{project_id}", response_model=SceneOut, status_code=status.HTTP_201_CREATED)
def create_scene(project_id: str, data: SceneCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise HTTPException(404, "Project not found")
    plan = StoryPlan(
        title=project.title, type=project.story_type, duration=data.duration, style=project.style,
        scenes=[{
            "id": f"scene_{uuid.uuid4().hex[:6]}", "type": data.type, "title": data.title,
            "duration": data.duration, "narration": data.narration, "on_screen_text": data.on_screen_text or data.title,
            "mood": data.mood, "visual_description": data.visual_description, "data": {},
        }],
    )
    count = db.query(Scene).filter(Scene.project_id == project.id).count()
    rows = build_scene_rows(db, project, plan, engine="manual")
    rows[0].order_index = count
    db.commit()
    db.refresh(rows[0])
    return rows[0]


@router.get("/{scene_id}", response_model=SceneOut)
def get_scene(scene_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, _ = _scene_owned(db, scene_id, user)
    return scene


@router.patch("/{scene_id}", response_model=SceneOut)
def update_scene(scene_id: str, data: SceneUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, _ = _scene_owned(db, scene_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(scene, key, value)
    db.commit()
    db.refresh(scene)
    return scene


@router.delete("/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scene(scene_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, project = _scene_owned(db, scene_id, user)
    db.delete(scene)
    db.commit()
    _reindex(db, project.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{scene_id}/duplicate", response_model=SceneOut)
def duplicate_scene(scene_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, project = _scene_owned(db, scene_id, user)
    dup = Scene(
        project_id=scene.project_id, order_index=scene.order_index + 1, type=scene.type,
        title=f"{scene.title} (copy)", duration=scene.duration, narration=scene.narration,
        on_screen_text=scene.on_screen_text, mood=scene.mood, visual_description=scene.visual_description,
        document=copy.deepcopy(scene.document), animation=copy.deepcopy(scene.animation),
        transition=copy.deepcopy(scene.transition), status=scene.status,
        generation_meta=copy.deepcopy(scene.generation_meta),
    )
    db.add(dup)
    db.flush()
    others = db.scalars(select(Scene).where(Scene.project_id == project.id, Scene.id != dup.id).order_by(Scene.order_index)).all()
    ordered = sorted([*others, dup], key=lambda s: (s.order_index, 0 if s.id != dup.id else 1))
    for i, s in enumerate(ordered):
        s.order_index = i
    db.commit()
    db.refresh(dup)
    return dup


@router.post("/{scene_id}/split", response_model=list[SceneOut])
def split_scene(scene_id: str, data: SceneSplit, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, project = _scene_owned(db, scene_id, user)
    if data.at_time >= scene.duration - 0.5:
        raise HTTPException(422, "Split point is too close to the end of the scene")
    tracks = (scene.animation or {}).get("tracks") or []
    second = Scene(
        project_id=scene.project_id, order_index=scene.order_index + 1, type=scene.type,
        title=f"{scene.title} (part 2)", duration=round(scene.duration - data.at_time, 2),
        narration="", on_screen_text=scene.on_screen_text, mood=scene.mood,
        visual_description=scene.visual_description, document=copy.deepcopy(scene.document),
        animation={"tracks": _shift_tracks(tracks, data.at_time)},
        transition=copy.deepcopy(scene.transition), status=scene.status,
        generation_meta=copy.deepcopy(scene.generation_meta),
    )
    scene.duration = round(data.at_time, 2)
    scene.animation = {"tracks": [t for t in tracks if all(kf.get("t", 0) <= data.at_time for kf in t.get("keyframes", []))]}
    scene.title = f"{scene.title} (part 1)"
    db.add(second)
    db.commit()
    _reindex(db, project.id)
    db.refresh(scene)
    db.refresh(second)
    return [scene, second]


@router.put("/by-project/{project_id}/reorder", response_model=list[SceneOut])
def reorder_scenes(project_id: str, data: SceneReorder, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project is None or project.user_id != user.id:
        raise HTTPException(404, "Project not found")
    scenes = {s.id: s for s in db.scalars(select(Scene).where(Scene.project_id == project.id)).all()}
    if set(scenes) != set(data.scene_ids):
        raise HTTPException(422, "scene_ids must contain exactly the project's scenes")
    for i, sid in enumerate(data.scene_ids):
        scenes[sid].order_index = i
    db.commit()
    return [scenes[sid] for sid in data.scene_ids]


@router.post("/{scene_id}/rebuild", response_model=SceneOut)
def rebuild_scene(scene_id: str, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Re-render a scene's visuals from its structured fields (after editing text/data)."""
    from app.services.story.engine import characters_for_project
    from app.services.svg.templates import SceneContext, render_scene

    scene, project = _scene_owned(db, scene_id, user)
    plan_scene = dict((scene.generation_meta or {}).get("plan_scene") or {
        "id": scene.id, "type": scene.type, "title": scene.title, "duration": scene.duration,
        "narration": scene.narration, "on_screen_text": scene.on_screen_text, "mood": scene.mood,
        "visual_description": scene.visual_description, "data": {},
    })
    editable = ("type", "title", "narration", "on_screen_text", "mood", "visual_description")
    for key in editable:
        if key in payload and payload[key] is not None:
            plan_scene[key] = payload[key]
    if isinstance(payload.get("data"), dict):
        plan_scene["data"] = {**(plan_scene.get("data") or {}), **payload["data"]}
    plan_scene["duration"] = scene.duration
    from app.schemas.story import ScenePlan

    sp = ScenePlan.model_validate(plan_scene)
    chars = characters_for_project(db, user.id, project.series_id)
    ctx = SceneContext(
        scene=sp.model_dump(), palette=project.palette or {},
        width=project.width, height=project.height, style=project.style, duration=scene.duration,
        characters=[{"name": c.name, "appearance": c.appearance or {}, "colors": c.colors or {}, "poses": c.poses or {}} for c in chars],
    )
    doc = render_scene(ctx)
    scene.type = sp.type
    scene.title = sp.title or scene.title
    scene.narration = sp.narration
    scene.on_screen_text = sp.on_screen_text
    scene.mood = sp.mood
    scene.visual_description = sp.visual_description
    scene.document = doc
    scene.animation = doc.get("animation", {})
    scene.transition = doc.get("transition", {})
    scene.generation_meta = {**(scene.generation_meta or {}), "plan_scene": sp.model_dump()}
    db.commit()
    db.refresh(scene)
    return scene


@router.post("/{scene_id}/regenerate", response_model=SceneOut)
def regenerate(scene_id: str, data: SceneRegenerateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, _ = _scene_owned(db, scene_id, user)
    return regenerate_scene(db, user, scene, data.instructions)


@router.post("/{scene_id}/ai-accent", response_model=SceneOut)
def ai_accent(scene_id: str, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, project = _scene_owned(db, scene_id, user)
    prompt = str(payload.get("prompt") or "subtle decorative accent")
    try:
        fragment = generate_accent_svg(db, user, project, prompt)
    except NoProviderConfigured:
        raise AppError(409, "Configure an AI provider to generate SVG accents.", "no_provider")
    except AIProviderError as exc:
        raise AppError(502, f"SVG generation failed: {exc.message[:300]}", "provider_error")
    layer_id = f"accent-{uuid.uuid4().hex[:6]}"
    doc = copy.deepcopy(scene.document or {})
    doc.setdefault("layers", []).append({
        "id": layer_id, "name": "AI accent", "type": "shape", "svg": fragment,
        "opacity": 0.9, "origin": [project.width / 2, project.height / 2], "locked": False, "hidden": False,
    })
    animation = copy.deepcopy(scene.animation or {"tracks": []})
    animation.setdefault("tracks", []).append({
        "target": layer_id, "property": "opacity",
        "keyframes": [{"t": 0, "value": 0, "easing": "easeOut"}, {"t": 1.0, "value": 0.9, "easing": "easeOut"}],
    })
    scene.document = doc
    scene.animation = animation
    db.commit()
    db.refresh(scene)
    return scene


@router.get("/{scene_id}/svg")
def scene_svg(scene_id: str, t: float | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scene, _ = _scene_owned(db, scene_id, user)
    tracks = (scene.animation or {}).get("tracks") or []
    svg = compile_scene_svg(scene.document or {}, tracks, t)
    return Response(content=svg, media_type="image/svg+xml")


@router.post("/{scene_id}/narration-preview")
def narration_preview(scene_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Synthesize the scene narration with TTS and return it for in-editor playback."""
    from fastapi.responses import FileResponse

    from app.core.config import settings
    from app.services.render.audio import synthesize_narration
    from app.services.tts.service import TTSUnavailable

    scene, _ = _scene_owned(db, scene_id, user)
    if not (scene.narration or "").strip():
        raise AppError(422, "This scene has no narration text.", "empty_narration")
    clips, warnings = synthesize_narration(db, user, [{"id": scene.id, "narration": scene.narration}])
    if not clips:
        raise AppError(409, warnings[0] if warnings else "No text-to-speech backend is available.", "tts_unavailable")
    media = "audio/mpeg" if clips[0].path.endswith(".mp3") else "audio/wav"
    return FileResponse(clips[0].path, media_type=media, filename=f"narration-{scene.id[:8]}")
