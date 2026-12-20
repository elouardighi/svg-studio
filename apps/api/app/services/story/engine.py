"""The story engine: understanding -> plan -> script -> scenes -> consistency."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, forbidden
from app.core.svg_sanitize import sanitize_svg_fragment
from app.db.models import Character, Episode, Memory, Project, Scene, Series, User
from app.schemas.story import BriefIn, GenerateStoryIn, ScenePlan, StoryPlan
from app.services.ai.base import AIProviderError, ChatMessage
from app.services.ai.manager import NoProviderConfigured, chat, resolve_targets
from app.services.characters.generator import (
    derive_appearance,
    derive_colors,
    derive_voice,
    generate_expressions,
    generate_poses,
    reference_svg,
)
from app.services.story import prompts
from app.services.story.parser import JSONParseError, parse_json
from app.services.story.template_engine import template_memory_plan, template_plan
from app.services.svg.templates import SceneContext, render_scene
from app.services.svg.tokens import palette_for

ASPECTS = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "4:3": (1440, 1080),
}


@dataclass
class PlanResult:
    plan: StoryPlan
    engine: str = "template"
    provider: str = ""
    model: str = ""
    warnings: list[str] = field(default_factory=list)


def aspect_size(aspect: str, width: int | None = None, height: int | None = None) -> tuple[int, int]:
    if width and height:
        return width, height
    return ASPECTS.get(aspect, (1920, 1080))


# --- context ---------------------------------------------------------------

def series_context(db: Session, series_id: str | None, exclude_project: str | None = None) -> str:
    if not series_id:
        return ""
    series = db.get(Series, series_id)
    if not series:
        return ""
    episodes = db.scalars(select(Episode).where(Episode.series_id == series_id).order_by(Episode.number)).all()
    lines = [
        "SERIES CONTEXT (keep continuity):",
        f"Series: {series.title}",
        f"Visual identity: {json.dumps(series.visual_identity or {})}",
        f"Palette: {json.dumps(series.palette or {})}",
        f"Continuity rules: {json.dumps(series.continuity_rules or {})}",
        f"Summary so far: {series.summary or 'none'}",
    ]
    for ep in episodes[:12]:
        if ep.project_id and ep.project_id != exclude_project:
            lines.append(f"Episode {ep.number}: {ep.title} - {ep.summary or ''}")
    return "\n".join(lines)


def character_context(db: Session, user_id: str, series_id: str | None) -> str:
    chars = db.scalars(select(Character).where(Character.user_id == user_id)).all()
    relevant = [c for c in chars if not series_id or c.series_id in (series_id, None)]
    if not relevant:
        return ""
    lines = ["CHARACTER LIBRARY (reuse these names and looks):"]
    for c in relevant[:12]:
        desc = c.description or ""
        lines.append(f"- {c.name} ({c.role or 'character'}): {desc[:140]}")
    return "\n".join(lines)


def memory_context(db: Session, user_id: str, memory_ids: list[str]) -> tuple[str, list[Memory]]:
    if not memory_ids:
        return "", []
    memories = db.scalars(
        select(Memory).where(Memory.user_id == user_id, Memory.id.in_(memory_ids))
    ).all()
    if not memories:
        return "", []
    lines = ["MEMORIES THE USER EXPLICITLY SELECTED (use their real details):"]
    for m in memories:
        lines.append(
            f"- [{m.happened_on or 'date unknown'}] {m.title} @ {m.location or 'unknown'}: "
            f"{m.text or m.description}"
        )
    return "\n".join(lines), list(memories)


def _consent_check(db: Session, user_id: str, req: BriefIn, project: Project | None = None) -> None:
    """Memories are private: never send them to a cloud provider without consent."""
    if not req.memory_ids:
        return
    if project is not None and not project.allow_cloud_ai:
        raise forbidden("This project is set to local AI only, but no local model is configured for planning.")
    if req.consent_cloud:
        return
    try:
        targets = resolve_targets(db, user_id, "story_plan")
    except NoProviderConfigured:
        return
    if all(not t.provider.is_local for t in targets):
        raise forbidden(
            "Your selected memories are private and the configured AI provider is in the cloud. "
            "Allow cloud AI for this request or configure a local model."
        )


# --- plan generation -------------------------------------------------------

def normalize_plan(plan: StoryPlan, target_duration: float | None) -> StoryPlan:
    seen: set[str] = set()
    for i, scene in enumerate(plan.scenes):
        sid = scene.id or f"scene_{i + 1:03d}"
        while sid in seen:
            sid = f"{sid}_{i}"
        scene.id = sid
        seen.add(sid)
        scene.duration = max(1.0, min(120.0, float(scene.duration)))
        if not scene.narration:
            scene.narration = scene.on_screen_text or scene.visual_description or ""
        if not scene.on_screen_text:
            scene.on_screen_text = (scene.narration or "")[:80]
        if not isinstance(scene.data, dict):
            scene.data = {}
    if target_duration and target_duration > 0:
        total = sum(s.duration for s in plan.scenes) or 1
        factor = target_duration / total
        for s in plan.scenes:
            s.duration = round(max(1.0, s.duration * factor), 1)
    plan.duration = round(sum(s.duration for s in plan.scenes), 1)
    return plan


def _ai_plan(db: Session, user: User, req: BriefIn, context: str, project: Project | None = None) -> PlanResult:
    duration = req.duration or 60
    understanding = ""
    try:
        u_msgs = [
            ChatMessage("system", prompts.understanding_system()),
            ChatMessage("user", f"Brief: {req.brief}\nStyle: {req.style or 'dreamy'}\nContext:\n{context}"),
        ]
        u_result = chat(db, user.id, "story_plan", u_msgs, json_mode=True, project_id=project.id if project else None)
        understanding = json.dumps(parse_json(u_result.text))
    except (AIProviderError, JSONParseError):
        pass

    system = ChatMessage("system", prompts.planner_system(context, duration, req.aspect or "16:9"))
    user_msg = ChatMessage(
        "user",
        f"Brief: {req.brief}\nRequested duration: {duration}s\nStyle: {req.style or 'dreamy'}"
        + (f"\nStory type: {req.story_type}" if req.story_type else "")
        + (f"\nBrief analysis: {understanding}" if understanding else ""),
    )
    result = chat(db, user.id, "story_plan", [system, user_msg], json_mode=True, project_id=project.id if project else None)
    provider, model = result.provider, result.model
    try:
        plan = StoryPlan.model_validate(parse_json(result.text))
    except (ValidationError, JSONParseError) as exc:
        repair_msgs = [
            system,
            user_msg,
            ChatMessage("assistant", result.text[:12000]),
            ChatMessage("user", f"That JSON was invalid: {str(exc)[:800]}. Return the corrected complete JSON object only."),
        ]
        repaired = chat(db, user.id, "story_plan", repair_msgs, json_mode=True, project_id=project.id if project else None)
        plan = StoryPlan.model_validate(parse_json(repaired.text))
        provider, model = repaired.provider, repaired.model

    plan = normalize_plan(plan, duration)

    # Script polish: one pass to make narration flow as a single voice.
    try:
        script_msgs = [
            ChatMessage("system", prompts.script_system()),
            ChatMessage("user", json.dumps(plan.model_dump(), ensure_ascii=False)),
        ]
        script_result = chat(db, user.id, "script", script_msgs, json_mode=True, project_id=project.id if project else None)
        by_id = {s.get("id"): s for s in parse_json(script_result.text).get("scenes", []) if isinstance(s, dict)}
        for scene in plan.scenes:
            patch = by_id.get(scene.id) or {}
            if patch.get("narration"):
                scene.narration = str(patch["narration"])[:600]
            if patch.get("on_screen_text"):
                scene.on_screen_text = str(patch["on_screen_text"])[:160]
    except (AIProviderError, JSONParseError):
        pass

    return PlanResult(plan=plan, engine="ai", provider=provider, model=model)


def generate_plan(db: Session, user: User, req: BriefIn, project: Project | None = None) -> PlanResult:
    _consent_check(db, user.id, req, project)
    ctx_parts = [
        series_context(db, req.series_id or (project.series_id if project else None), project.id if project else None),
        character_context(db, user.id, req.series_id or (project.series_id if project else None)),
        memory_context(db, user.id, req.memory_ids)[0],
    ]
    context = "\n\n".join(p for p in ctx_parts if p)
    try:
        return _ai_plan(db, user, req, context, project)
    except NoProviderConfigured:
        return PlanResult(plan=template_plan(req.brief, req.duration or 60, req.style or "dreamy", req.story_type),
                          engine="template",
                          warnings=["No AI provider is configured, so the built-in template engine structured your brief."])
    except (AIProviderError, ValidationError, JSONParseError) as exc:
        fallback = template_plan(req.brief, req.duration or 60, req.style or "dreamy", req.story_type)
        return PlanResult(plan=fallback, engine="template",
                          warnings=[f"The AI plan could not be completed ({str(exc)[:220]}). The template engine was used instead."])


# --- applying a plan to a project -----------------------------------------

def _resolve_palette(db: Session, style: str, series_id: str | None, plan: StoryPlan, existing: dict | None = None) -> dict:
    palette = palette_for(style, existing)
    if series_id:
        series = db.get(Series, series_id)
        if series and series.palette:
            palette = palette_for(style, {**palette, **series.palette})
    if plan.palette:
        palette = palette_for(style, {**palette, **plan.palette})
    return palette


def ensure_plan_characters(db: Session, user: User, plan: StoryPlan, series_id: str | None, palette: dict) -> list[Character]:
    characters: list[Character] = []
    for plan_char in plan.characters:
        name = (plan_char.name or "").strip()
        if not name:
            continue
        query = select(Character).where(Character.user_id == user.id, Character.name.ilike(name))
        existing = db.scalars(query).first()
        if existing:
            characters.append(existing)
            continue
        appearance = derive_appearance(name)
        colors = derive_colors(name, palette)
        char = Character(
            user_id=user.id,
            series_id=series_id,
            name=name,
            role=plan_char.role or "character",
            description=plan_char.description or "",
            personality="",
            appearance=appearance,
            colors={**colors, **(plan_char.colors or {})},
            voice=derive_voice(name),
            tags=[],
        )
        char.poses = generate_poses(name, char.appearance, char.colors)
        char.expressions = generate_expressions(name, char.appearance, char.colors)
        char.reference_svg = reference_svg(name, char.appearance, char.colors)
        db.add(char)
        db.flush()
        characters.append(char)
    return characters


def characters_for_project(db: Session, user_id: str, series_id: str | None) -> list[Character]:
    chars = db.scalars(select(Character).where(Character.user_id == user_id)).all()
    if series_id:
        return [c for c in chars if c.series_id in (series_id, None)]
    return list(chars)


def build_scene_rows(db: Session, project: Project, plan: StoryPlan, engine: str) -> list[Scene]:
    palette = project.palette or _resolve_palette(db, project.style, project.series_id, plan)
    characters = characters_for_project(db, project.user_id if hasattr(project, "user_id") else "", project.series_id)
    series = db.get(Series, project.series_id) if project.series_id else None
    char_dicts = [
        {"name": c.name, "appearance": c.appearance or {}, "colors": c.colors or {}, "poses": c.poses or {}}
        for c in characters
    ]
    rows: list[Scene] = []
    for idx, sp in enumerate(plan.scenes):
        scene_dict = sp.model_dump()
        ctx = SceneContext(
            scene=scene_dict,
            palette=palette,
            width=project.width,
            height=project.height,
            style=project.style,
            duration=sp.duration,
            characters=char_dicts,
            series={"palette": series.palette if series else {}, "visual_identity": series.visual_identity if series else {}},
        )
        doc = render_scene(ctx)
        row = Scene(
            project_id=project.id,
            order_index=idx,
            type=sp.type,
            title=sp.title or sp.on_screen_text or f"Scene {idx + 1}",
            duration=sp.duration,
            narration=sp.narration,
            on_screen_text=sp.on_screen_text,
            mood=sp.mood,
            visual_description=sp.visual_description,
            document=doc,
            animation=doc.get("animation", {"tracks": []}),
            transition=doc.get("transition", {"type": "fade", "duration": 0.4}),
            status="ready",
            generation_meta={"engine": engine, "plan_scene": scene_dict},
        )
        db.add(row)
        rows.append(row)
    return rows


def generate_story(db: Session, user: User, req: GenerateStoryIn) -> tuple[Project, PlanResult]:
    project = db.get(Project, req.project_id) if req.project_id else None
    if project and project.user_id != user.id:
        raise AppError(404, "Project not found", "not_found")
    brief = BriefIn(**req.model_dump(exclude={"project_id", "title", "create_project", "replace_scenes"}))
    result = generate_plan(db, user, brief, project)

    if project is None:
        width, height = aspect_size(req.aspect or "16:9")
        palette = _resolve_palette(db, req.style or result.plan.style, req.series_id, result.plan)
        project = Project(
            user_id=user.id,
            title=(req.title or result.plan.title or "Untitled project")[:255],
            description=result.plan.scenes[0].narration[:500] if result.plan.scenes else "",
            story_type=req.story_type or result.plan.type,
            style=req.style or result.plan.style,
            aspect=req.aspect or "16:9",
            width=width,
            height=height,
            fps=30,
            status="ready",
            brief=req.brief,
            palette=palette,
            series_id=req.series_id,
            allow_cloud_ai=req.consent_cloud,
        )
        db.add(project)
        db.flush()
    else:
        project.brief = req.brief
        project.plan = {}
        if req.style:
            project.style = req.style
        if req.title:
            project.title = req.title
        if req.series_id:
            project.series_id = req.series_id

    if req.replace_scenes:
        db.query(Scene).filter(Scene.project_id == project.id).delete()
    base_index = db.query(Scene).filter(Scene.project_id == project.id).count()

    ensure_plan_characters(db, user, result.plan, project.series_id, project.palette or {})
    rows = build_scene_rows(db, project, result.plan, result.engine)
    for i, row in enumerate(rows):
        row.order_index = base_index + i
    project.plan = result.plan.model_dump()
    project.script = {
        "engine": result.engine,
        "provider": result.provider,
        "model": result.model,
        "warnings": result.warnings,
        "narration": [s.narration for s in result.plan.scenes],
    }
    project.status = "ready"
    db.commit()
    db.refresh(project)
    return project, result


# --- memories --------------------------------------------------------------

def generate_from_memories(db: Session, user: User, memory_ids: list[str], project_id: str | None, style: str, consent_cloud: bool = False) -> tuple[Project, PlanResult]:
    memories = db.scalars(select(Memory).where(Memory.user_id == user.id, Memory.id.in_(memory_ids))).all()
    if not memories:
        raise AppError(404, "No memories found for those ids", "not_found")
    if memory_ids and not consent_cloud:
        try:
            targets = resolve_targets(db, user.id, "memory_to_scenes")
            if all(not t.provider.is_local for t in targets):
                raise forbidden("Memories are private. Enable cloud AI consent or use a local model.")
        except NoProviderConfigured:
            pass
    result: PlanResult | None = None
    try:
        mem_json = [
            {"title": m.title, "date": m.happened_on, "location": m.location, "text": m.text, "description": m.description,
             "people": m.people, "mood": m.mood}
            for m in memories
        ]
        msgs = [
            ChatMessage("system", prompts.memory_scenes_system()),
            ChatMessage("user", f"Style: {style}\nMemories: {json.dumps(mem_json, ensure_ascii=False)}"),
        ]
        ai = chat(db, user.id, "memory_to_scenes", msgs, json_mode=True, project_id=project_id)
        data = parse_json(ai.text)
        scenes = [ScenePlan.model_validate(s) for s in data.get("scenes", [])]
        plan = StoryPlan(
            title=data.get("title") or memories[0].title,
            type="personal_story",
            duration=sum(s.duration for s in scenes),
            style=style,
            scenes=scenes,
        )
        plan = normalize_plan(plan, None)
        result = PlanResult(plan=plan, engine="ai", provider=ai.provider, model=ai.model)
    except NoProviderConfigured:
        result = PlanResult(plan=template_memory_plan([m.__dict__ for m in memories], style), engine="template",
                            warnings=["No AI provider configured; memories were arranged with the template engine."])
    except (AIProviderError, JSONParseError, ValidationError) as exc:
        result = PlanResult(plan=template_memory_plan([m.__dict__ for m in memories], style), engine="template",
                            warnings=[f"AI scene generation failed ({str(exc)[:200]}); template engine used."])

    project = db.get(Project, project_id) if project_id else None
    if project and project.user_id != user.id:
        raise AppError(404, "Project not found", "not_found")
    if project is None:
        width, height = 1920, 1080
        project = Project(
            user_id=user.id, title=result.plan.title, description="A story made from memories",
            story_type="personal_story", style=style, aspect="16:9", width=width, height=height,
            fps=30, status="ready", brief="Made from the memory shelf",
            palette=_resolve_palette(db, style, None, result.plan), allow_cloud_ai=consent_cloud,
        )
        db.add(project)
        db.flush()
    else:
        db.query(Scene).filter(Scene.project_id == project.id).delete()
    ensure_plan_characters(db, user, result.plan, project.series_id, project.palette or {})
    build_scene_rows(db, project, result.plan, result.engine)
    project.plan = result.plan.model_dump()
    project.script = {"engine": result.engine, "warnings": result.warnings, "narration": [s.narration for s in result.plan.scenes]}
    db.commit()
    db.refresh(project)
    return project, result


# --- scene regeneration ----------------------------------------------------

def regenerate_scene(db: Session, user: User, scene: Scene, instructions: str) -> Scene:
    project = db.get(Project, scene.project_id)
    if project is None or project.user_id != user.id:
        raise AppError(404, "Scene not found", "not_found")
    plan_scene = (scene.generation_meta or {}).get("plan_scene") or {
        "id": scene.id, "type": scene.type, "title": scene.title, "duration": scene.duration,
        "narration": scene.narration, "on_screen_text": scene.on_screen_text, "mood": scene.mood,
        "visual_description": scene.visual_description, "data": {},
    }
    try:
        msgs = [
            ChatMessage("system", prompts.scene_regenerate_system()),
            ChatMessage("user", f"Scene JSON: {json.dumps(plan_scene, ensure_ascii=False)}\nInstructions: {instructions or 'Make it better.'}"),
        ]
        result = chat(db, user.id, "scene_generation", msgs, json_mode=True, project_id=project.id)
        data = parse_json(result.text)
        updated = {**plan_scene, **{k: v for k, v in data.items() if v is not None}}
        updated["duration"] = scene.duration
        sp = ScenePlan.model_validate(updated)
    except NoProviderConfigured:
        raise AppError(409, "Configure an AI provider to regenerate scenes, or edit the scene manually.", "no_provider")
    except (AIProviderError, JSONParseError, ValidationError) as exc:
        raise AppError(502, f"Scene regeneration failed: {str(exc)[:300]}", "provider_error")
    characters = characters_for_project(db, user.id, project.series_id)
    ctx = SceneContext(
        scene=sp.model_dump(), palette=project.palette or palette_for(project.style),
        width=project.width, height=project.height, style=project.style, duration=sp.duration,
        characters=[{"name": c.name, "appearance": c.appearance or {}, "colors": c.colors or {}, "poses": c.poses or {}} for c in characters],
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


# --- AI SVG accent ---------------------------------------------------------

def generate_accent_svg(db: Session, user: User, project: Project, prompt_text: str) -> str:
    palette = project.palette or palette_for(project.style)
    msgs = [
        ChatMessage("system", prompts.accent_svg_system()),
        ChatMessage("user", f"Decorative accent for: {prompt_text}\nPalette: {json.dumps(palette)}"),
    ]
    result = chat(db, user.id, "scene_svg", msgs)
    fragment = result.text.strip()
    if fragment.startswith("<svg"):
        start, end = fragment.find(">"), fragment.rfind("</svg>")
        fragment = fragment[start + 1:end] if end > start else fragment
    return sanitize_svg_fragment(fragment, project.width, project.height)


# --- assistant -------------------------------------------------------------

def project_chat(db: Session, user: User, project: Project, message: str) -> tuple[str, str]:
    scenes = db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.order_index)).all()
    facts = (
        f"Project '{project.title}' ({project.aspect}, {project.width}x{project.height}, {project.fps} fps) "
        f"has {len(scenes)} scenes, total {sum(s.duration for s in scenes):.1f}s. "
        f"Style: {project.style}. Story type: {project.story_type}."
    )
    try:
        msgs = [
            ChatMessage("system", "You are the assistant inside SVG Studio, a video editor. Answer concisely and helpfully. "
                                  "You know the project facts given by the user; do not invent settings."),
            ChatMessage("user", f"Project facts: {facts}\n\nUser: {message}"),
        ]
        result = chat(db, user.id, "chat", msgs, project_id=project.id)
        return result.text.strip(), "ai"
    except NoProviderConfigured:
        return (
            f"I can't use an AI model yet because no provider is configured. Meanwhile, here's what I know: {facts} "
            "Add a provider in Settings â†’ AI Providers to unlock full assistance.",
            "local",
        )
    except AIProviderError as exc:
        return f"The AI provider failed: {exc.message[:300]}. Project facts: {facts}", "local"


# --- consistency -----------------------------------------------------------

def check_consistency(db: Session, user: User, project: Project) -> dict:
    issues: list[str] = []
    scenes = db.scalars(select(Scene).where(Scene.project_id == project.id).order_by(Scene.order_index)).all()
    if not scenes:
        issues.append("The project has no scenes.")
    if any(s.duration < 1 for s in scenes):
        issues.append("Some scenes are shorter than one second.")
    total = sum(s.duration for s in scenes)
    if total > 900:
        issues.append(f"Total duration {total:.0f}s is very long for one render; consider splitting episodes.")
    plan = project.plan or {}
    plan_chars = {c.get("name", "").lower() for c in plan.get("characters", []) if isinstance(c, dict)}
    lib_chars = {c.name.lower() for c in characters_for_project(db, user.id, project.series_id)}
    missing = plan_chars - lib_chars
    if missing:
        issues.append(f"Characters missing from the library: {', '.join(sorted(missing))}.")
    series_issues: list[str] = []
    if project.series_id and project.plan:
        series = db.get(Series, project.series_id)
        if series and series.continuity_rules:
            rules = series.continuity_rules.get("must_include", [])
            text = json.dumps(project.plan).lower()
            for rule in rules:
                if str(rule).lower() not in text:
                    series_issues.append(f"Series continuity rule not found in this episode: {rule}")
    issues.extend(series_issues)
    ai_issues: list[str] = []
    ai_note = ""
    try:
        ctx = series_context(db, project.series_id, project.id)
        msgs = [
            ChatMessage("system", prompts.consistency_system()),
            ChatMessage("user", f"Series context:\n{ctx or 'none'}\n\nPlan:\n{json.dumps(project.plan, ensure_ascii=False)[:12000]}"),
        ]
        result = chat(db, user.id, "consistency", msgs, json_mode=True, project_id=project.id)
        data = parse_json(result.text)
        ai_issues = [str(i) for i in data.get("issues", [])][:10]
        ai_note = f"Checked by {result.provider}/{result.model}"
    except NoProviderConfigured:
        ai_note = "AI consistency check unavailable (no provider configured); local checks only."
    except (AIProviderError, JSONParseError):
        ai_note = "AI consistency check failed; local checks only."
    return {"issues": issues + ai_issues, "local_issues": issues, "ai_note": ai_note}
