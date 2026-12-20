"""Narration synthesis and audio mixing for the render pipeline."""
from __future__ import annotations

import hashlib
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User
from app.services.music.composer import compose_timeline, write_wav
from app.services.render import ffmpeg as ff
from app.services.tts.service import TTSUnavailable, synthesize

SR = 44100


@dataclass
class NarrationClip:
    scene_id: str
    path: str
    duration: float
    text: str


def read_wav(path: str | Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            raise ValueError("Expected 16-bit PCM WAV")
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if wf.getnchannels() > 1:
            data = data.reshape(-1, wf.getnchannels()).mean(axis=1)
        return data


def silence(duration: float) -> np.ndarray:
    return np.zeros(max(1, int(duration * SR)), dtype=np.float32)


def place(buffer: np.ndarray, clip: np.ndarray, offset: float) -> None:
    start = int(offset * SR)
    if start >= len(buffer) or len(clip) == 0:
        return
    end = min(len(buffer), start + len(clip))
    buffer[start:end] += clip[: end - start]


def _tts_cache_dir() -> Path:
    cache = settings.storage_path / "cache" / "tts"
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def synthesize_narration(
    db: Session, user: User, scenes: list[dict], voice: str = ""
) -> tuple[list[NarrationClip], list[str]]:
    """Synthesize narration for scenes that have text. Returns clips + warnings."""
    clips: list[NarrationClip] = []
    warnings: list[str] = []
    cache = _tts_cache_dir()
    for scene in scenes:
        text = (scene.get("narration") or "").strip()
        if not text:
            continue
        key = hashlib.sha256(f"{text}|{voice}|{settings.tts_provider}".encode()).hexdigest()[:24]
        existing = next(iter(cache.glob(f"{key}.*")), None)
        if existing is not None:
            clips.append(NarrationClip(scene["id"], str(existing), ff.probe_duration(existing), text))
            continue
        try:
            result = synthesize(db, user, text, cache / key, voice=voice)
            duration = ff.probe_duration(result.path)
            clips.append(NarrationClip(scene["id"], result.path, duration, text))
        except TTSUnavailable as exc:
            warnings.append(f"Narration skipped for scene {scene['id']}: {exc}")
    return clips, warnings


def build_narration_buffer(clips: list[NarrationClip], scene_starts: dict[str, float], total: float, workdir: Path) -> np.ndarray:
    buffer = np.zeros(int(total * SR) + SR, dtype=np.float32)
    for clip in clips:
        start = scene_starts.get(clip.scene_id, 0.0)
        wav_path = workdir / f"tts-{clip.scene_id}.wav"
        try:
            ff.decode_audio(clip.path, wav_path)
            place(buffer, read_wav(wav_path), start)
        except Exception:  # noqa: BLE001 - a missing clip must not kill the render
            continue
    return buffer[: int(total * SR)]


def build_music_buffer(scene_starts: list[tuple[float, str]], total: float, out_path: Path, seed: int = 0) -> np.ndarray:
    samples = compose_timeline(scene_starts, total, seed)
    write_wav(samples, out_path)
    return samples


def _smooth(x: np.ndarray, window: int = 4096) -> np.ndarray:
    kernel = np.ones(window, dtype=np.float32) / window
    return np.convolve(x, kernel, mode="same")


def mix_master(narration: np.ndarray, music: np.ndarray, out_path: Path, music_volume: float = 0.22) -> Path:
    length = max(len(narration), len(music))
    voice = np.pad(narration, (0, length - len(narration)))
    bed = np.pad(music, (0, length - len(music)))
    if np.max(np.abs(bed)) > 0:
        bed = bed / np.max(np.abs(bed))
    envelope = _smooth(np.abs(voice), 4096)
    envelope = np.clip(envelope * 6.0, 0, 1)
    duck = 1.0 - 0.6 * envelope
    mixed = voice + bed * music_volume * duck
    peak = float(np.max(np.abs(mixed)) or 1)
    mixed = np.tanh(mixed / peak * 1.1) * 0.9
    return Path(write_wav(mixed.astype(np.float32), out_path))
