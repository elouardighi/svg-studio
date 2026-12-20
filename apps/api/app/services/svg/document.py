"""Scene document builder and text layout helpers."""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

from app.services.svg.tokens import FONTS


def esc(text: str) -> str:
    return escape(str(text or ""))


def wrap_text(text: str, max_chars: int) -> list[str]:
    """Greedy word wrap; max_chars is an approximation of visual width."""
    lines: list[str] = []
    for raw_line in str(text or "").splitlines() or [""]:
        words = raw_line.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            if len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def text_block(
    text: str,
    x: float,
    y: float,
    size: float,
    *,
    fill: str,
    weight: int = 400,
    anchor: str = "start",
    line_height: float = 1.25,
    family: str = "sans",
    max_chars: int = 46,
    opacity: float = 1.0,
    letter_spacing: float = 0,
    id_prefix: str | None = None,
    word_ids: bool = False,
) -> str:
    lines = wrap_text(text, max_chars)
    tspans = []
    for i, line in enumerate(lines):
        dy = 0 if i == 0 else size * line_height
        word_attr = ""
        content = esc(line)
        if word_ids and id_prefix:
            words = line.split(" ")
            spans = []
            for j, word in enumerate(words):
                spans.append(f'<tspan id="{id_prefix}-w{i}-{j}">{esc(word)}</tspan>')
            content = " ".join(spans)
        tspans.append(f'<tspan x="{x:.1f}" dy="{dy:.1f}"{word_attr}>{content}</tspan>')
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONTS[family]}" font-size="{size:.1f}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" letter-spacing="{letter_spacing}" '
        f'opacity="{opacity}">' + "".join(tspans) + "</text>"
    )


class SceneBuilder:
    """Accumulates layers and metadata for one scene document."""

    def __init__(self, width: int, height: int, palette: dict, style: str = "dreamy", title: str = ""):
        self.width = width
        self.height = height
        self.palette = palette
        self.style = style
        self.title = title
        self.layers: list[dict] = []
        self.background: dict = {"type": "gradient", "decoration": "none"}
        self.meta: dict = {}

    def set_background(self, kind: str = "gradient", decoration: str = "none", colors: list[str] | None = None) -> None:
        self.background = {"type": kind, "decoration": decoration, "colors": colors or []}

    def add(
        self,
        layer_id: str,
        svg: str,
        *,
        name: str = "",
        kind: str = "shape",
        opacity: float = 1.0,
        origin: tuple[float, float] | None = None,
        locked: bool = False,
        hidden: bool = False,
    ) -> str:
        self.layers.append({
            "id": layer_id,
            "name": name or layer_id,
            "type": kind,
            "svg": svg,
            "opacity": opacity,
            "origin": list(origin or (self.width / 2, self.height / 2)),
            "locked": locked,
            "hidden": hidden,
        })
        return layer_id

    def build(self, duration: float, transition: dict | None = None) -> dict:
        return {
            "width": self.width,
            "height": self.height,
            "background": self.background,
            "layers": self.layers,
            "meta": {"style": self.style, "template": self.meta.get("template", "custom"), **self.meta},
            "duration": duration,
            "transition": transition or {"type": "fade", "duration": 0.4},
        }


# --- decorative backgrounds ------------------------------------------------

def gradient_background(width: int, height: int, palette: dict, angle: int = 135) -> str:
    rad = math.radians(angle)
    x1 = 50 - math.cos(rad) * 50
    y1 = 50 - math.sin(rad) * 50
    x2 = 50 + math.cos(rad) * 50
    y2 = 50 + math.sin(rad) * 50
    return (
        f'<defs>'
        f'<linearGradient id="bg-grad" x1="{x1:.1f}%" y1="{y1:.1f}%" x2="{x2:.1f}%" y2="{y2:.1f}%">'
        f'<stop offset="0%" stop-color="{palette["bg1"]}"/>'
        f'<stop offset="55%" stop-color="{palette["bg2"]}"/>'
        f'<stop offset="100%" stop-color="{palette["bg3"]}"/>'
        f'</linearGradient>'
        f'<radialGradient id="bg-glow" cx="50%" cy="40%" r="60%">'
        f'<stop offset="0%" stop-color="{palette["glow"]}" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="{palette["glow"]}" stop-opacity="0"/>'
        f'</radialGradient>'
        f'</defs>'
        f'<rect width="{width}" height="{height}" fill="url(#bg-grad)"/>'
        f'<rect width="{width}" height="{height}" fill="url(#bg-glow)"/>'
    )


def decoration_svg(kind: str, width: int, height: int, palette: dict, seed: int = 7) -> str:
    """Deterministic decorative layer (stars, particles, waves, grid)."""
    import random

    rng = random.Random(seed)
    parts: list[str] = []
    if kind == "stars":
        for _ in range(70):
            x, y = rng.uniform(0, width), rng.uniform(0, height * 0.8)
            r = rng.choice([0.8, 1.2, 1.8, 2.4])
            o = rng.uniform(0.2, 0.8)
            parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{palette["ink"]}" opacity="{o:.2f}"/>')
    elif kind == "particles":
        for _ in range(36):
            x, y = rng.uniform(0, width), rng.uniform(0, height)
            r = rng.uniform(2, 7)
            o = rng.uniform(0.08, 0.35)
            parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="{palette["accent2"]}" opacity="{o:.2f}"/>')
    elif kind == "waves":
        for i in range(3):
            y = height * (0.72 + i * 0.09)
            amp = 40 + i * 18
            path = f"M0 {y:.0f}"
            for x in range(0, width + 120, 120):
                path += f" Q {x + 60} {y - amp} {x + 120} {y:.0f}"
            path += f" L {width} {height} L 0 {height} Z"
            parts.append(f'<path d="{path}" fill="{palette["accent"]}" opacity="{0.06 + i * 0.03:.2f}"/>')
    elif kind == "grid":
        step = max(48, width // 30)
        for x in range(0, width, step):
            parts.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}" stroke="{palette["ink"]}" stroke-opacity="0.04"/>')
        for y in range(0, height, step):
            parts.append(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="{palette["ink"]}" stroke-opacity="0.04"/>')
    elif kind == "bokeh":
        for _ in range(14):
            x, y = rng.uniform(0, width), rng.uniform(0, height)
            r = rng.uniform(30, 140)
            parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{palette["accent"]}" opacity="{rng.uniform(0.02, 0.07):.3f}"/>')
    return "".join(parts)
