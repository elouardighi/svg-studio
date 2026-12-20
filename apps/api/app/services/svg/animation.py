"""Animation tracks and easing.

A track targets an element id inside a compiled scene and animates one property:

    {"target": "title", "property": "opacity",
     "keyframes": [{"t": 0, "value": 0, "easing": "easeOut"}, {"t": 0.8, "value": 1}]}

Supported properties: opacity, translate (value [x, y]), scale (value number),
rotate (degrees), draw (stroke dash progress 0..1), fill (hex color).
"""
from __future__ import annotations

import math


def clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def ease(name: str, p: float) -> float:
    p = clamp01(p)
    if name == "linear":
        return p
    if name == "easeIn":
        return p * p
    if name == "easeOut":
        return 1 - (1 - p) ** 2
    if name == "easeInOut":
        return 2 * p * p if p < 0.5 else 1 - ((-2 * p + 2) ** 2) / 2
    if name == "easeOutBack":
        c1, c3 = 1.70158, 2.70158
        return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2
    if name == "easeOutQuint":
        return 1 - (1 - p) ** 5
    if name == "spring":
        return 1 - math.exp(-6 * p) * math.cos(10 * p)
    return p


def track(target: str, prop: str, keyframes: list[dict]) -> dict:
    return {"target": target, "property": prop, "keyframes": keyframes}


def kf(t: float, value, easing: str = "easeOut") -> dict:
    return {"t": round(max(0.0, t), 3), "value": value, "easing": easing}


# --- presets ---------------------------------------------------------------

def fade_in(target: str, start: float = 0, duration: float = 0.8, final: float = 1.0) -> dict:
    return track(target, "opacity", [kf(start, 0), kf(start + duration, final)])


def fade_out(target: str, start: float, duration: float = 0.5) -> dict:
    return track(target, "opacity", [kf(start, 1), kf(start + duration, 0)])


def slide_in(target: str, start: float = 0, duration: float = 0.8, direction: str = "up", distance: float = 60) -> dict:
    dx, dy = {"up": (0, distance), "down": (0, -distance), "left": (distance, 0), "right": (-distance, 0)}.get(direction, (0, distance))
    return track(target, "translate", [kf(start, [dx, dy], "easeOutQuint"), kf(start + duration, [0, 0], "easeOutQuint")])


def scale_in(target: str, start: float = 0, duration: float = 0.7, from_scale: float = 0.6) -> dict:
    return track(target, "scale", [kf(start, from_scale, "easeOutBack"), kf(start + duration, 1.0)])


def draw_on(target: str, start: float = 0, duration: float = 1.0) -> dict:
    return track(target, "draw", [kf(start, 0, "easeInOut"), kf(start + duration, 1, "easeInOut")])


def idle_bob(target: str, duration: float, amplitude: float = 6) -> dict:
    return track(target, "translate", [
        kf(0, [0, 0], "easeInOut"), kf(duration / 2, [0, -amplitude], "easeInOut"), kf(duration, [0, 0], "easeInOut"),
    ])


def staggered_fade(targets: list[str], start: float = 0, step: float = 0.18, duration: float = 0.6) -> list[dict]:
    return [fade_in(t, start + i * step, duration) for i, t in enumerate(targets)]


def typewriter_words(prefix: str, line_word_counts: list[int], start: float, per_word: float = 0.12) -> list[dict]:
    tracks = []
    t = start
    for line_idx, count in enumerate(line_word_counts):
        for word_idx in range(count):
            tracks.append(fade_in(f"{prefix}-w{line_idx}-{word_idx}", t, 0.18))
            t += per_word
    return tracks


def merge_tracks(*groups) -> list[dict]:
    tracks: list[dict] = []
    for group in groups:
        if group is None:
            continue
        if isinstance(group, dict):
            tracks.append(group)
        else:
            tracks.extend(group)
    return tracks


# --- evaluation ------------------------------------------------------------

def _interp_value(a, b, p: float):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * p
    if isinstance(a, list) and isinstance(b, list):
        return [_interp_value(x, y, p) for x, y in zip(a, b)]
    if isinstance(a, str) and isinstance(b, str) and a.startswith("#") and b.startswith("#"):
        try:
            ca = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
            cb = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
            return "#" + "".join(f"{int(x + (y - x) * p):02x}" for x, y in zip(ca, cb))
        except ValueError:
            return b if p > 0.5 else a
    return b if p >= 0.5 else a


def evaluate_track(tr: dict, t: float):
    """Value of a track at time t (seconds)."""
    frames = tr.get("keyframes") or []
    if not frames:
        return None
    if t <= frames[0]["t"]:
        return frames[0]["value"]
    for prev, nxt in zip(frames, frames[1:]):
        if prev["t"] <= t <= nxt["t"]:
            span = max(1e-6, nxt["t"] - prev["t"])
            p = (t - prev["t"]) / span
            p = ease(nxt.get("easing") or "linear", p)
            return _interp_value(prev["value"], nxt["value"], p)
    return frames[-1]["value"]


def tracks_at(tracks: list[dict], t: float) -> dict[str, dict]:
    """Map element id -> {property: value} at time t."""
    state: dict[str, dict] = {}
    for tr in tracks or []:
        target = tr.get("target")
        prop = tr.get("property")
        if not target or not prop:
            continue
        value = evaluate_track(tr, t)
        if value is None:
            continue
        state.setdefault(target, {})[prop] = value
    return state
