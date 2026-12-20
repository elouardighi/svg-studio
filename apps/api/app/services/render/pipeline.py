"""The render pipeline.

Deterministic, resumable and cache-aware:
validate -> narration -> timeline -> music/mix -> frames (cached per scene) ->
encode -> exports -> verify.

Every frame is a pure function of (scene document, animation tracks, time, size, fps),
so a scene segment can be reused across renders and after an interruption.
"""
from __future__ import annotations

import hashlib
import json
import logging
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ExportJob, Project, RenderJob, RenderSegment, Scene, User
from app.db.session import SessionLocal
from app.services.render import ffmpeg as ff
from app.services.render.audio import (
    build_music_buffer,
    build_narration_buffer,
    mix_master,
    silence,
    synthesize_narration,
)
from app.services.render.rasterizer import Rasterizer, RenderError
from app.services.render.subtitles import build_script_txt, build_srt
from app.services.svg.compiler import compile_scene_svg

logger = logging.getLogger(__name__)

BATCH_FRAMES = 150


class RenderCancelled(Exception):
    pass


@dataclass
class SceneTiming:
    scene: Scene
    index: int
    start: float = 0.0
    frames: int = 0
    duration: float = 0.0

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass
class RenderContext:
    job: RenderJob
    project: Project
    user: User | None
    timings: list[SceneTiming] = field(default_factory=list)
    total: float = 0.0
    audio_path: Path | None = None
    srt_path: Path | None = None
    warnings: list[str] = field(default_factory=list)
    workdir: Path = Path()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _bg_color(project: Project) -> str:
    palette = project.palette or {}
    return palette.get("bg1") or "#0b0f1a"


def _fade_alpha(t: float, duration: float, transition: dict, is_first: bool, is_last: bool) -> float:
    kind = (transition or {}).get("type", "fade")
    if kind == "cut":
        return 1.0
    fade = min(float((transition or {}).get("duration", 0.4) or 0.4), duration / 4)
    if fade <= 0:
        return 1.0
    alpha = 1.0
    if not is_first and t < fade:
        alpha = min(alpha, t / fade)
    if not is_last and t > duration - fade:
        alpha = min(alpha, max(0.0, (duration - t) / fade))
    return max(0.0, min(1.0, alpha))


class RenderPipeline:
    def __init__(self, job_id: str):
        self.job_id = job_id

    # --- progress helpers --------------------------------------------------
    def _update(self, db: Session, job: RenderJob, progress: float | None = None, stage: str | None = None) -> None:
        if progress is not None:
            job.progress = round(max(0.0, min(100.0, progress)), 2)
        if stage is not None:
            job.stage = stage
        job.updated_at = utcnow()
        db.commit()

    def _check_cancel(self, db: Session, job: RenderJob) -> None:
        db.refresh(job)
        if job.cancel_requested:
            raise RenderCancelled()

    # --- entrypoint ---------------------------------------------------------
    def run(self) -> None:
        db = SessionLocal()
        job = db.get(RenderJob, self.job_id)
        if job is None:
            db.close()
            return
        try:
            self._run(db, job)
        except RenderCancelled:
            job.status = "cancelled"
            job.stage = "cancelled"
            job.finished_at = utcnow()
            db.commit()
        except Exception as exc:  # noqa: BLE001 - persist any failure for the UI
            logger.exception("Render %s failed", self.job_id)
            job.status = "failed"
            job.stage = "failed"
            job.error = f"{type(exc).__name__}: {exc}"[:4000]
            job.finished_at = utcnow()
            db.commit()
        finally:
            db.close()

    # --- main ---------------------------------------------------------------
    def _run(self, db: Session, job: RenderJob) -> None:
        project = db.get(Project, job.project_id)
        if project is None:
            raise RenderError("Project not found")
        scenes = db.scalars(
            select(Scene).where(Scene.project_id == project.id).order_by(Scene.order_index)
        ).all()
        if not scenes:
            raise RenderError("Nothing to render: the project has no scenes")
        opts = job.settings or {}
        fps = int(job.fps or project.fps or 30)
        width = int(job.width or project.width)
        height = int(job.height or project.height)
        if width % 2 or height % 2:
            width -= width % 2
            height -= height % 2
            job.width, job.height = width, height
        user = db.get(User, job.user_id)
        workdir = settings.storage_path / "renders" / job.id
        workdir.mkdir(parents=True, exist_ok=True)
        job.status = "rendering"
        job.started_at = utcnow()
        self._update(db, job, 2, "Validating project")

        # 1. Narration -------------------------------------------------------
        clips = []
        if opts.get("include_narration", True) and user is not None:
            self._update(db, job, 4, "Generating narration")
            scene_dicts = [
                {"id": s.id, "narration": s.narration, "on_screen_text": s.on_screen_text}
                for s in scenes
            ]
            clips, tts_warnings = synthesize_narration(db, user, scene_dicts, voice=opts.get("voice", ""))
            job.settings = {**opts, "warnings": tts_warnings}
            db.commit()
            self._check_cancel(db, job)

        # 2. Timeline --------------------------------------------------------
        self._update(db, job, 10, "Building timeline")
        clip_by_scene = {c.scene_id: c for c in clips}
        timings: list[SceneTiming] = []
        frame_cursor = 0
        for idx, scene in enumerate(scenes):
            duration = float(scene.duration or 5)
            clip = clip_by_scene.get(scene.id)
            if clip and clip.duration + 0.25 > duration:
                duration = min(duration + 20, clip.duration + 0.35)
            frames = max(1, round(duration * fps))
            timings.append(SceneTiming(scene=scene, index=idx, start=frame_cursor / fps,
                                       frames=frames, duration=frames / fps))
            frame_cursor += frames
        total = frame_cursor / fps
        job.duration = round(total, 3)
        db.commit()

        # 3. Music + mix -----------------------------------------------------
        audio_path: Path | None = None
        try:
            if opts.get("include_music", True):
                self._update(db, job, 13, "Composing music")
                mood_override = opts.get("music_mood")
                music_times = [(t.start, mood_override or t.scene.mood or "dreamy") for t in timings]
                music = build_music_buffer(music_times, total, workdir / "music.wav", seed=int(hashlib.sha256(project.id.encode()).hexdigest()[:6], 16))
            else:
                music = silence(total)
            narration = (
                build_narration_buffer(clips, {t.scene.id: t.start for t in timings}, total, workdir)
                if clips else silence(total)
            )
            self._update(db, job, 15, "Mixing audio")
            audio_path = mix_master(narration, music, workdir / "master.wav")
        except Exception as exc:  # noqa: BLE001 - video can render without audio
            job.settings = {**job.settings, "warnings": [*job.settings.get("warnings", []), f"Audio skipped: {exc}"]}
            db.commit()
        self._check_cancel(db, job)

        # 4. Subtitles -------------------------------------------------------
        srt_path = workdir / "subtitles.srt"
        build_srt(
            [{"start": t.start, "duration": t.duration, "text": t.scene.narration or t.scene.on_screen_text} for t in timings],
            srt_path,
        )
        script_path = build_script_txt(
            project.title,
            [{"type": t.scene.type, "duration": t.duration, "mood": t.scene.mood,
              "narration": t.scene.narration, "on_screen_text": t.scene.on_screen_text,
              "visual_description": t.scene.visual_description} for t in timings],
            workdir / "script.txt",
        )

        # 5. Frames ----------------------------------------------------------
        self._update(db, job, 16, "Rendering SVG frames")
        rasterizer = Rasterizer()
        segments_root = settings.storage_path / "cache" / "segments"
        segments_root.mkdir(parents=True, exist_ok=True)
        db.query(RenderSegment).filter(RenderSegment.render_job_id == job.id).delete()
        db.commit()
        segment_frames: list[list[Path]] = []
        done_frames = 0
        total_frames = sum(t.frames for t in timings)
        for t in timings:
            self._check_cancel(db, job)
            content_hash = self._content_hash(t, width, height, fps, project, len(timings))
            cache_dir = segments_root / content_hash
            frames = sorted(cache_dir.glob("f*.png"))
            if len(frames) != t.frames:
                cache_dir.mkdir(parents=True, exist_ok=True)
                for stale in cache_dir.glob("f*.png"):
                    stale.unlink()
                svgs = [self._frame_svg(t, i, fps, project, len(timings)) for i in range(t.frames)]
                for offset in range(0, len(svgs), BATCH_FRAMES):
                    self._check_cancel(db, job)
                    batch = svgs[offset: offset + BATCH_FRAMES]
                    batch_dir = cache_dir / f"_batch{offset}"
                    rasterizer.rasterize(batch, batch_dir, width)
                    for j, path in enumerate(sorted(batch_dir.glob("f*.png"))):
                        path.rename(cache_dir / f"f{offset + j:06d}.png")
                    import shutil
                    shutil.rmtree(batch_dir, ignore_errors=True)
                    batch_done = done_frames + min(offset + len(batch), t.frames)
                    self._update(db, job, 16 + 69 * batch_done / max(1, total_frames), "Rendering SVG frames")
                frames = sorted(cache_dir.glob("f*.png"))
                if len(frames) != t.frames:
                    raise RenderError(f"Scene {t.index + 1}: expected {t.frames} frames, got {len(frames)}")
            segment_frames.append(frames)
            db.add(RenderSegment(render_job_id=job.id, scene_id=t.scene.id, content_hash=content_hash,
                                 path=str(cache_dir), frame_count=len(frames), status="done"))
            done_frames += t.frames
            db.commit()
            self._update(db, job, 16 + 69 * done_frames / max(1, total_frames), "Rendering SVG frames")

        # 6. Encode ----------------------------------------------------------
        self._check_cancel(db, job)
        self._update(db, job, 87, "Encoding video")
        all_frames = chain.from_iterable(segment_frames)
        fmt = job.format or "mp4"
        burn = opts.get("burn_subtitles", False)
        output: Path
        if fmt in ("mp4", "webm"):
            output = workdir / f"output.{fmt}"
            ff.encode_video(all_frames, fps, audio_path, output, format=fmt, burn_srt=srt_path if burn else None)
        elif fmt == "gif":
            tmp_video = workdir / "gif-source.mp4"
            if not tmp_video.exists():
                ff.encode_video(all_frames, fps, audio_path, tmp_video, format="mp4", burn_srt=srt_path if burn else None)
            self._update(db, job, 92, "Converting GIF")
            output = ff.make_gif(tmp_video, workdir / "output.gif")
        elif fmt == "png_sequence":
            output = workdir / "output-frames.zip"
            with zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as zf:
                for i, frame in enumerate(all_frames):
                    zf.write(frame, arcname=f"frame_{i:06d}.png")
        else:
            raise RenderError(f"Unsupported format: {fmt}")

        # 7. Exports ---------------------------------------------------------
        self._update(db, job, 95, "Writing exports")
        rel = lambda p: p.relative_to(settings.storage_path).as_posix()
        job.output_path = rel(output)
        job.output_size = output.stat().st_size
        exports = [
            ExportJob(render_job_id=job.id, user_id=job.user_id, kind="video", format=fmt, path=rel(output), size_bytes=output.stat().st_size),
            ExportJob(render_job_id=job.id, user_id=job.user_id, kind="srt", format="srt", path=rel(srt_path), size_bytes=srt_path.stat().st_size),
            ExportJob(render_job_id=job.id, user_id=job.user_id, kind="script", format="txt", path=rel(script_path), size_bytes=script_path.stat().st_size),
        ]
        db.add_all(exports)
        try:
            assets_zip = self._asset_pack(project, scenes, workdir / "assets.zip")
            db.add(ExportJob(render_job_id=job.id, user_id=job.user_id, kind="assets", format="zip",
                             path=rel(assets_zip), size_bytes=assets_zip.stat().st_size))
        except Exception as exc:  # noqa: BLE001
            job.settings = {**job.settings, "warnings": [*job.settings.get("warnings", []), f"Asset pack skipped: {exc}"]}
        db.commit()

        # 8. Verify ----------------------------------------------------------
        self._update(db, job, 97, "Verifying output")
        if fmt in ("mp4", "webm"):
            info = ff.verify_video(output, expected_duration=total)
            job.settings = {**job.settings, "verified": info}
        job.status = "completed"
        job.stage = "completed"
        job.progress = 100
        job.finished_at = utcnow()
        db.commit()
        self._dispatch_webhook(db, job, project)

    # --- helpers ------------------------------------------------------------
    def _content_hash(self, t: SceneTiming, width: int, height: int, fps: int, project: Project, scene_count: int) -> str:
        payload = {
            "document": t.scene.document,
            "animation": t.scene.animation,
            "transition": t.scene.transition,
            "frames": t.frames,
            "fps": fps,
            "size": [width, height],
            "bg": _bg_color(project),
            "first": t.index == 0,
            "last": t.index == scene_count - 1,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:40]

    def _frame_svg(self, t: SceneTiming, frame: int, fps: int, project: Project, scene_count: int) -> str:
        time = frame / fps
        tracks = (t.scene.animation or {}).get("tracks") or []
        svg = compile_scene_svg(t.scene.document or {}, tracks, time)
        alpha = _fade_alpha(time, t.duration, t.scene.transition or {}, t.index == 0, t.index == scene_count - 1)
        if alpha < 0.999:
            w = int(t.scene.document.get("width") or project.width)
            h = int(t.scene.document.get("height") or project.height)
            svg = svg[: -len("</svg>")] + (
                f'<rect width="{w}" height="{h}" fill="{_bg_color(project)}" opacity="{1 - alpha:.3f}"/></svg>'
            )
        return svg

    def _asset_pack(self, project: Project, scenes: list[Scene], out_path: Path) -> Path:
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            bundle = {
                "project": {
                    "id": project.id, "title": project.title, "description": project.description,
                    "story_type": project.story_type, "style": project.style, "aspect": project.aspect,
                    "width": project.width, "height": project.height, "fps": project.fps,
                    "palette": project.palette, "plan": project.plan, "script": project.script,
                    "brief": project.brief,
                },
                "scenes": [
                    {"id": s.id, "order": s.order_index, "type": s.type, "title": s.title,
                     "duration": s.duration, "narration": s.narration, "on_screen_text": s.on_screen_text,
                     "document": s.document, "animation": s.animation, "transition": s.transition}
                    for s in scenes
                ],
                "format": "svg-studio-project/1",
            }
            zf.writestr("project.json", json.dumps(bundle, indent=2, ensure_ascii=False))
            for i, scene in enumerate(scenes):
                tracks = (scene.animation or {}).get("tracks") or []
                end = max((kf["t"] for tr in tracks for kf in tr.get("keyframes", [])), default=0)
                svg = compile_scene_svg(scene.document or {}, tracks, end)
                zf.writestr(f"scenes/scene_{i + 1:02d}.svg", svg)
            zf.writestr("README.txt", "SVG Studio project bundle. project.json contains the full editable project.\n")
        return out_path

    def _dispatch_webhook(self, db: Session, job: RenderJob, project: Project) -> None:
        try:
            from app.services.webhooks.service import dispatch_event

            dispatch_event(db, job.user_id, "render.completed", {
                "render_id": job.id, "project_id": project.id, "project_title": project.title,
                "format": job.format, "duration": job.duration, "output_path": job.output_path,
            })
        except Exception:  # noqa: BLE001 - webhooks are best effort
            logger.exception("Webhook dispatch failed")
