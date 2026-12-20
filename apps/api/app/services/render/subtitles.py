"""Subtitle and script exports."""
from __future__ import annotations

import re
from pathlib import Path


def format_ts(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _chunks(text: str, max_chars: int = 88) -> list[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text or "") if s.strip()]
    chunks: list[str] = []
    for sentence in sentences:
        while len(sentence) > max_chars:
            cut = sentence.rfind(" ", 0, max_chars)
            cut = cut if cut > 20 else max_chars
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            chunks.append(sentence)
    return chunks or ([text.strip()] if text and text.strip() else [])


def build_cues(scene_windows: list[dict], max_chars: int = 88) -> list[tuple[float, float, str]]:
    """scene_windows: [{start, duration, text}] -> timed subtitle cues."""
    cues: list[tuple[float, float, str]] = []
    for window in scene_windows:
        text = (window.get("text") or "").strip()
        if not text:
            continue
        start = float(window["start"])
        end = start + max(0.5, float(window["duration"]))
        pieces = _chunks(text, max_chars)
        if not pieces:
            continue
        total_chars = sum(len(p) for p in pieces) or 1
        t = start
        for piece in pieces:
            share = (len(piece) / total_chars) * (end - start)
            cues.append((t, min(end, t + share), piece))
            t += share
    return cues


def build_srt(scene_windows: list[dict], out_path: str | Path) -> Path:
    cues = build_cues(scene_windows)
    lines = []
    for i, (start, end, text) in enumerate(cues, start=1):
        lines.append(f"{i}\n{format_ts(start)} --> {format_ts(end)}\n{text}\n")
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def build_script_txt(project_title: str, scenes: list[dict], out_path: str | Path) -> Path:
    lines = [f"{project_title}", "=" * len(project_title), ""]
    for i, scene in enumerate(scenes, start=1):
        lines.append(f"SCENE {i:02d} · {scene.get('type', '')} · {scene.get('duration', 0):.1f}s · {scene.get('mood', '')}")
        if scene.get("on_screen_text"):
            lines.append(f"  ON SCREEN: {scene['on_screen_text']}")
        if scene.get("narration"):
            lines.append(f"  NARRATION: {scene['narration']}")
        if scene.get("visual_description"):
            lines.append(f"  VISUAL: {scene['visual_description']}")
        lines.append("")
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
