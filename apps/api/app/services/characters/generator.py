"""Character studio helpers: deterministic appearance and pose generation."""
from __future__ import annotations

import hashlib

from app.services.svg.components import DEFAULT_CHARACTER_COLORS, EXPRESSIONS, POSES, character

SKIN_TONES = ["#f6d5b8", "#eebc9a", "#d9a077", "#b97b54", "#8d5524", "#6b3e24"]
HAIR_COLORS = ["#2c1e1a", "#4a2f24", "#7a4a2a", "#b0793f", "#d9c07a", "#8a8f98", "#b23a48", "#3d3d8f"]
HAIR_STYLES = ["short", "long", "bun", "curly", "side", "bald"]
SHIRT_COLORS = ["#8b5cf6", "#22d3ee", "#f472b6", "#fb923c", "#34d399", "#eab308", "#ef4444", "#60a5fa"]
VOICE_STYLES = ["warm", "bright", "calm", "playful", "deep", "gentle"]


def _seed(name: str) -> int:
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)


def derive_colors(name: str, palette: dict | None = None) -> dict:
    seed = _seed(name or "character")
    palette = palette or {}
    colors = dict(DEFAULT_CHARACTER_COLORS)
    colors["skin"] = SKIN_TONES[seed % len(SKIN_TONES)]
    colors["hair"] = HAIR_COLORS[(seed // 7) % len(HAIR_COLORS)]
    colors["shirt"] = palette.get("accent") or SHIRT_COLORS[(seed // 13) % len(SHIRT_COLORS)]
    colors["pants"] = "#2b3245"
    colors["accent"] = palette.get("accent2") or "#22d3ee"
    return colors


def derive_appearance(name: str) -> dict:
    seed = _seed(name or "character")
    return {
        "hair_style": HAIR_STYLES[(seed // 3) % len(HAIR_STYLES)],
        "expression": EXPRESSIONS[(seed // 11) % len(EXPRESSIONS)],
        "height": 1.0,
    }


def derive_voice(name: str) -> dict:
    seed = _seed(name or "character")
    return {"style": VOICE_STYLES[seed % len(VOICE_STYLES)], "provider": "", "voice_id": ""}


def generate_poses(name: str, appearance: dict | None = None, colors: dict | None = None) -> dict[str, str]:
    appearance = appearance or derive_appearance(name)
    colors = colors or derive_colors(name)
    hair = appearance.get("hair_style", "short")
    poses: dict[str, str] = {}
    for pose in POSES:
        expression = "happy" if pose in ("happy", "waving") else ("sad" if pose == "sad" else ("surprised" if pose == "surprised" else ("thinking" if pose == "thinking" else "neutral")))
        poses[pose] = character(
            x=100, y=390, scale=1.0, pose=pose, expression=expression,
            colors=colors, hair_style=hair, id_prefix=f"{name.lower().replace(' ', '-')}-{pose}",
        )
    return poses


def generate_expressions(name: str, appearance: dict | None = None, colors: dict | None = None) -> dict[str, str]:
    appearance = appearance or derive_appearance(name)
    colors = colors or derive_colors(name)
    hair = appearance.get("hair_style", "short")
    return {
        expr: character(x=100, y=390, scale=1.0, pose="standing", expression=expr, colors=colors, hair_style=hair, id_prefix=f"{name.lower().replace(' ', '-')}-{expr}")
        for expr in EXPRESSIONS
    }


def reference_svg(name: str, appearance: dict | None = None, colors: dict | None = None) -> str:
    appearance = appearance or derive_appearance(name)
    colors = colors or derive_colors(name)
    body = character(x=100, y=390, scale=1.0, pose="standing", expression=appearance.get("expression", "happy"),
                     colors=colors, hair_style=appearance.get("hair_style", "short"), id_prefix="reference")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="400" viewBox="0 0 200 400">'
        f'<rect width="200" height="400" fill="none"/>{body}</svg>'
    )
