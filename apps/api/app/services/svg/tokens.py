"""Design tokens for the SVG engine.

Every scene is rendered from one palette so a project (or a whole series) stays
visually consistent. Palettes are plain dicts so they can be stored in the database
and overridden by a brand kit or series identity.
"""

STYLES: dict[str, dict] = {
    "dreamy": {
        "bg1": "#1b1035", "bg2": "#3d1d63", "bg3": "#0e1b3d",
        "ink": "#f6f1ff", "muted": "#c9b8e8", "accent": "#b18cff", "accent2": "#4fe3d0",
        "card": "#241640", "card_ink": "#f6f1ff", "glow": "#b18cff",
    },
    "cinematic": {
        "bg1": "#0b0f1a", "bg2": "#182742", "bg3": "#3a1d1d",
        "ink": "#f4f6fb", "muted": "#9fb0cc", "accent": "#ffb86b", "accent2": "#6bb8ff",
        "card": "#121a2b", "card_ink": "#f4f6fb", "glow": "#ffb86b",
    },
    "playful": {
        "bg1": "#2a1145", "bg2": "#5d1d72", "bg3": "#0d2c4d",
        "ink": "#fff7ef", "muted": "#f4c7e8", "accent": "#ffd166", "accent2": "#66e0ff",
        "card": "#371852", "card_ink": "#fff7ef", "glow": "#ffd166",
    },
    "minimal": {
        "bg1": "#0c0c12", "bg2": "#141422", "bg3": "#0c0c12",
        "ink": "#f2f2f7", "muted": "#9a9aab", "accent": "#c4b5fd", "accent2": "#67e8f9",
        "card": "#17171f", "card_ink": "#f2f2f7", "glow": "#c4b5fd",
    },
    "nostalgic": {
        "bg1": "#241512", "bg2": "#43291f", "bg3": "#1a110d",
        "ink": "#f6ead9", "muted": "#cdb393", "accent": "#e9a368", "accent2": "#87b6a7",
        "card": "#2f1e17", "card_ink": "#f6ead9", "glow": "#e9a368",
    },
    "dark": {
        "bg1": "#05070c", "bg2": "#0d1420", "bg3": "#1a0b1f",
        "ink": "#eef1f7", "muted": "#8b95a7", "accent": "#8b5cf6", "accent2": "#22d3ee",
        "card": "#0c111b", "card_ink": "#eef1f7", "glow": "#8b5cf6",
    },
    "warm": {
        "bg1": "#2b1610", "bg2": "#51291a", "bg3": "#1d0f0b",
        "ink": "#fff2e4", "muted": "#e0b998", "accent": "#ff9f68", "accent2": "#ffd166",
        "card": "#3a1e15", "card_ink": "#fff2e4", "glow": "#ff9f68",
    },
    "corporate": {
        "bg1": "#0a1220", "bg2": "#132238", "bg3": "#0a1220",
        "ink": "#f0f4fa", "muted": "#9aabc2", "accent": "#4f8cff", "accent2": "#4fe3d0",
        "card": "#101b2c", "card_ink": "#f0f4fa", "glow": "#4f8cff",
    },
}

FONTS = {
    "sans": "Segoe UI, Inter, Helvetica Neue, Arial, sans-serif",
    "display": "Georgia, 'Palatino Linotype', 'Playfair Display', serif",
    "mono": "Cascadia Code, Consolas, 'SF Mono', monospace",
}

MOOD_ACCENTS = {
    "love": "#ff7aa8", "romance": "#ff7aa8", "hope": "#ffd166", "joy": "#ffd166",
    "happy": "#ffd166", "nostalgia": "#e9a368", "sad": "#7aa2ff", "sadness": "#7aa2ff",
    "tension": "#ff6b6b", "action": "#ff9f43", "dark": "#8b5cf6", "calm": "#4fe3d0",
    "cinematic": "#ffb86b", "dreamy": "#b18cff", "mystery": "#a78bfa",
}


def palette_for(style: str, overrides: dict | None = None) -> dict:
    palette = dict(STYLES.get(style, STYLES["dreamy"]))
    if overrides:
        palette.update({k: v for k, v in overrides.items() if isinstance(v, str) and v.startswith("#")})
    return palette


def mood_accent(mood: str, palette: dict) -> str:
    return MOOD_ACCENTS.get((mood or "").lower(), palette.get("accent", "#b18cff"))


def scaled(canvas: int) -> float:
    """Scale factor relative to a 1080p canvas, so layouts adapt to any size."""
    return canvas / 1080.0
