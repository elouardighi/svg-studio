"""Procedural background music.

Deterministic synthesis by mood: pad chords, arpeggio, bass and a soft pulse,
written as a 16-bit WAV. No samples and no licensing issues.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100

MOODS: dict[str, dict] = {
    "love":        {"root": 57, "mode": "major", "bpm": 72, "wave": "sine", "energy": 0.5},
    "romance":     {"root": 57, "mode": "major", "bpm": 72, "wave": "sine", "energy": 0.5},
    "happy":       {"root": 60, "mode": "major", "bpm": 100, "wave": "triangle", "energy": 0.7},
    "hope":        {"root": 60, "mode": "major", "bpm": 84, "wave": "sine", "energy": 0.6},
    "nostalgia":   {"root": 53, "mode": "major", "bpm": 66, "wave": "soft", "energy": 0.45},
    "sad":         {"root": 50, "mode": "minor", "bpm": 58, "wave": "soft", "energy": 0.35},
    "sadness":     {"root": 50, "mode": "minor", "bpm": 58, "wave": "soft", "energy": 0.35},
    "tension":     {"root": 52, "mode": "minor", "bpm": 88, "wave": "saw", "energy": 0.55},
    "action":      {"root": 45, "mode": "minor", "bpm": 120, "wave": "saw", "energy": 0.85},
    "dark":        {"root": 45, "mode": "minor", "bpm": 60, "wave": "soft", "energy": 0.4},
    "mystery":     {"root": 47, "mode": "minor", "bpm": 64, "wave": "soft", "energy": 0.4},
    "cinematic":   {"root": 48, "mode": "major", "bpm": 70, "wave": "sine", "energy": 0.7},
    "calm":        {"root": 55, "mode": "major", "bpm": 64, "wave": "sine", "energy": 0.35},
    "dreamy":      {"root": 55, "mode": "major", "bpm": 68, "wave": "sine", "energy": 0.45},
}

MAJOR_STEPS = [0, 2, 4, 5, 7, 9, 11]
MINOR_STEPS = [0, 2, 3, 5, 7, 8, 10]
PROGRESSIONS = {
    "major": [[0, 4, 5, 3], [0, 5, 3, 4], [0, 3, 4, 4]],
    "minor": [[0, 5, 3, 4], [0, 3, 5, 4], [0, 5, 2, 4]],
}


def _midi_to_hz(note: float) -> float:
    return 440.0 * (2 ** ((note - 69) / 12))


def _osc(wave_name: str, freq: np.ndarray | float, t: np.ndarray) -> np.ndarray:
    phase = 2 * np.pi * freq * t
    if wave_name == "triangle":
        return 2 / np.pi * np.arcsin(np.sin(phase))
    if wave_name == "saw":
        return 2 * ((phase / (2 * np.pi)) % 1) - 1
    if wave_name == "soft":
        return np.sin(phase) * 0.7 + np.sin(phase * 2) * 0.2 + np.sin(phase * 3) * 0.06
    return np.sin(phase)


def _envelope(n: int, attack: float, decay: float, sustain: float, release: float) -> np.ndarray:
    a = max(1, int(n * attack)); d = max(1, int(n * decay)); r = max(1, int(n * release))
    s = max(0, n - a - d - r)
    env = np.concatenate([
        np.linspace(0, 1, a, endpoint=False),
        np.linspace(1, sustain, d, endpoint=False),
        np.full(s, sustain),
        np.linspace(sustain, 0, r),
    ])
    return env[:n] if len(env) >= n else np.pad(env, (0, n - len(env)))


def compose_segment(duration: float, mood: str, seed: int = 0) -> np.ndarray:
    cfg = MOODS.get((mood or "").lower(), MOODS["dreamy"])
    rng = np.random.default_rng(seed)
    n = int(duration * SAMPLE_RATE)
    t = np.arange(n) / SAMPLE_RATE
    beat = 60 / cfg["bpm"]
    bar = beat * 4
    steps = MAJOR_STEPS if cfg["mode"] == "major" else MINOR_STEPS
    progression = PROGRESSIONS[cfg["mode"]][seed % len(PROGRESSIONS[cfg["mode"]])]
    out = np.zeros(n)
    n_bars = int(math.ceil(duration / bar)) + 1
    for b in range(n_bars):
        start = int(b * bar * SAMPLE_RATE)
        if start >= n:
            break
        length = min(n - start, int(bar * SAMPLE_RATE))
        tt = np.arange(length) / SAMPLE_RATE
        degree = progression[b % len(progression)]
        root = cfg["root"] + steps[degree % 7]
        chord = [root, root + steps[(degree + 2) % 7] - steps[degree % 7] + (4 if cfg["mode"] == "major" else 3), root + 7]
        # pad
        pad = sum(_osc(cfg["wave"], _midi_to_hz(note), tt) for note in chord) * 0.10
        pad *= _envelope(length, 0.25, 0.2, 0.7, 0.3)
        # bass
        bass = _osc("sine", _midi_to_hz(root - 12), tt) * 0.16
        bass *= _envelope(length, 0.05, 0.2, 0.6, 0.2)
        # arpeggio
        arp = np.zeros(length)
        pattern = [0, 2, 1, 2, 0, 1, 2, 1]
        step_len = int(beat / 2 * SAMPLE_RATE)
        for i, p in enumerate(pattern):
            s0 = i * step_len
            if s0 >= length:
                break
            seg = min(step_len, length - s0)
            note = chord[p % len(chord)] + 12
            env = np.exp(-np.linspace(0, 6, seg))
            arp[s0:s0 + seg] += _osc("triangle", _midi_to_hz(note), np.arange(seg) / SAMPLE_RATE) * env * 0.07
        # soft pulse for energetic moods
        pulse = np.zeros(length)
        if cfg["energy"] > 0.5:
            kick_len = int(0.12 * SAMPLE_RATE)
            for k in range(4):
                s0 = int(k * beat * SAMPLE_RATE)
                if s0 + kick_len >= length:
                    break
                kt = np.arange(kick_len) / SAMPLE_RATE
                pulse[s0:s0 + kick_len] += np.sin(2 * np.pi * (70 - 40 * kt) * kt) * np.exp(-kt * 30) * 0.12
        block = (pad + bass + arp + pulse) * (0.7 + 0.3 * cfg["energy"])
        out[start:start + length] += block[:length]
    # gentle mastering
    out = np.tanh(out * 1.2)
    fade = min(n, int(1.5 * SAMPLE_RATE))
    if fade > 0:
        out[:fade] *= np.linspace(0, 1, fade)
        out[-fade:] *= np.linspace(1, 0, fade)
    rng.random()  # keep rng deterministic use
    return out


def compose_timeline(scene_times: list[tuple[float, str]], total_duration: float, seed: int = 0) -> np.ndarray:
    """A music bed that changes mood with the scenes, crossfaded at boundaries."""
    n = int(total_duration * SAMPLE_RATE)
    out = np.zeros(n + SAMPLE_RATE)
    if not scene_times:
        seg = compose_segment(total_duration, "dreamy", seed)
        return seg[:n]
    for i, (start, mood) in enumerate(scene_times):
        end = scene_times[i + 1][0] if i + 1 < len(scene_times) else total_duration
        seg_duration = max(0.5, end - start + 1.0)
        seg = compose_segment(seg_duration, mood, seed + i)
        s0 = int(start * SAMPLE_RATE)
        s1 = min(len(out), s0 + len(seg))
        fade_len = min(int(0.8 * SAMPLE_RATE), s1 - s0)
        if fade_len > 0:
            seg[:fade_len] *= np.linspace(0, 1, fade_len)
        out[s0:s1] += seg[: s1 - s0]
    return out[:n]


def write_wav(samples: np.ndarray, path: str | Path) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1, 1)
    pcm = (clipped * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return str(path)


def compose_music(duration: float, mood: str, out_path: str | Path, seed: int = 0) -> str:
    samples = compose_segment(duration, mood, seed)
    peak = float(np.max(np.abs(samples)) or 1)
    return write_wav(samples / peak * 0.6, out_path)
