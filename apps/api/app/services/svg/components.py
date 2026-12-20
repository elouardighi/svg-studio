"""Reusable vector components: characters, faces, and scene objects.

All coordinates are local; every component is positioned with a transform so it can
be scaled and moved freely inside a scene layer.
"""
from __future__ import annotations

DEFAULT_CHARACTER_COLORS = {
    "skin": "#f2c9a8",
    "hair": "#3b2a24",
    "shirt": "#8b5cf6",
    "pants": "#2b3245",
    "shoes": "#191d29",
    "accent": "#22d3ee",
}

POSES = ["standing", "walking", "sitting", "talking", "happy", "sad", "surprised", "thinking", "waving"]
EXPRESSIONS = ["neutral", "happy", "sad", "surprised", "thinking", "wink", "love"]


def _eyes(cx: float, cy: float, expression: str, ink: str) -> str:
    lx, rx = cx - 16, cx + 16
    if expression in ("happy", "love"):
        return (
            f'<path d="M{lx-7} {cy} q7 -9 14 0" stroke="{ink}" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
            f'<path d="M{rx-7} {cy} q7 -9 14 0" stroke="{ink}" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
        )
    if expression == "wink":
        return (
            f'<path d="M{lx-7} {cy} q7 -8 14 0" stroke="{ink}" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
            f'<circle cx="{rx}" cy="{cy}" r="4" fill="{ink}"/>'
        )
    if expression == "sad":
        return (
            f'<circle cx="{lx}" cy="{cy+2}" r="3.6" fill="{ink}"/>'
            f'<circle cx="{rx}" cy="{cy+2}" r="3.6" fill="{ink}"/>'
            f'<path d="M{lx-8} {cy-8} q8 3 14 0" stroke="{ink}" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
            f'<path d="M{rx-6} {cy-8} q8 3 14 0" stroke="{ink}" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
        )
    if expression == "surprised":
        return f'<circle cx="{lx}" cy="{cy}" r="5" fill="{ink}"/><circle cx="{rx}" cy="{cy}" r="5" fill="{ink}"/>'
    if expression == "thinking":
        return (
            f'<circle cx="{lx}" cy="{cy}" r="3.4" fill="{ink}"/>'
            f'<circle cx="{rx}" cy="{cy-3}" r="3.4" fill="{ink}"/>'
        )
    return f'<circle cx="{lx}" cy="{cy}" r="3.6" fill="{ink}"/><circle cx="{rx}" cy="{cy}" r="3.6" fill="{ink}"/>'


def _mouth(cx: float, cy: float, expression: str, ink: str) -> str:
    if expression in ("happy", "love"):
        return f'<path d="M{cx-11} {cy} q11 13 22 0" stroke="{ink}" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
    if expression == "sad":
        return f'<path d="M{cx-10} {cy+6} q10 -11 20 0" stroke="{ink}" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
    if expression == "surprised":
        return f'<ellipse cx="{cx}" cy="{cy+3}" rx="6" ry="8" fill="{ink}"/>'
    if expression == "thinking":
        return f'<path d="M{cx-9} {cy+3} q9 -4 16 2" stroke="{ink}" stroke-width="3" fill="none" stroke-linecap="round"/>'
    return f'<path d="M{cx-8} {cy} q8 6 16 0" stroke="{ink}" stroke-width="3" fill="none" stroke-linecap="round"/>'


def _hair(style: str, cx: float, cy: float, r: float, color: str) -> str:
    if style == "long":
        return (
            f'<path d="M{cx-r-4} {cy-4} q-6 {r*2.2} 10 {r*2.4} l-4 -{r*0.9} Z" fill="{color}"/>'
            f'<path d="M{cx+r+4} {cy-4} q6 {r*2.2} -10 {r*2.4} l4 -{r*0.9} Z" fill="{color}"/>'
            f'<path d="M{cx-r} {cy-6} q0 -{r*1.25} {r} -{r*1.25} q{r} 0 {r} {r*1.25} q-{r*0.4} -{r*0.5} -{r} -{r*0.5} q-{r*0.6} 0 -{r} {r*0.5} Z" fill="{color}"/>'
        )
    if style == "bun":
        return (
            f'<circle cx="{cx}" cy="{cy-r-10}" r="{r*0.38}" fill="{color}"/>'
            f'<path d="M{cx-r} {cy-2} q0 -{r*1.1} {r} -{r*1.1} q{r} 0 {r} {r*1.1} q-{r*0.5} -{r*0.45} -{r} -{r*0.45} q-{r*0.5} 0 -{r} {r*0.45} Z" fill="{color}"/>'
        )
    if style == "curly":
        puffs = "".join(
            f'<circle cx="{cx + dx}" cy="{cy + dy}" r="{r*0.34}" fill="{color}"/>'
            for dx, dy in [(-r*0.7, -r*0.5), (0, -r*0.85), (r*0.7, -r*0.5), (-r*0.95, 0.1*r), (r*0.95, 0.1*r)]
        )
        return puffs
    if style == "bald":
        return ""
    if style == "short":
        return f'<path d="M{cx-r} {cy-3} q0 -{r*1.15} {r} -{r*1.15} q{r} 0 {r} {r*1.15} q-{r*0.55} -{r*0.4} -{r} -{r*0.4} q-{r*0.45} 0 -{r} {r*0.4} Z" fill="{color}"/>'
    # default: side part
    return (
        f'<path d="M{cx-r} {cy-2} q-2 -{r*1.1} {r*0.9} -{r*1.15} q{r*1.1} 0 {r*1.05} {r*0.9} q-{r*0.8} -{r*0.7} -{r*1.4} -{r*0.1} q-{r*0.3} {r*0.4} -{r*0.55} {r*0.55} Z" fill="{color}"/>'
    )


def character(
    *,
    x: float,
    y: float,
    scale: float = 1.0,
    pose: str = "standing",
    expression: str = "neutral",
    colors: dict | None = None,
    hair_style: str = "short",
    id_prefix: str = "char",
    facing: int = 1,
) -> str:
    """A stylized flat-vector person in a 200x400 local box, feet at y=390."""
    c = {**DEFAULT_CHARACTER_COLORS, **(colors or {})}
    ink = "#1c1420"
    pose = pose if pose in POSES else "standing"
    expression = expression if expression in EXPRESSIONS else "neutral"
    arm_l, arm_r = "M-52 178 q-24 34 -14 74", "M52 178 q24 34 14 74"
    if pose in ("waving", "happy"):
        arm_r = "M52 178 q34 -6 40 -58"
    if pose == "thinking":
        arm_r = "M52 178 q22 10 8 -40"
    if pose == "talking":
        arm_r = "M52 178 q30 10 28 -30"
    if pose == "sad":
        arm_l, arm_r = "M-52 178 q-10 42 2 76", "M52 178 q10 42 -2 76"
    leg_l, leg_r = "M-16 300 L-22 382", "M16 300 L22 382"
    if pose == "walking":
        leg_l, leg_r = "M-16 300 L-44 380", "M16 300 L48 380"
    if pose == "sitting":
        leg_l, leg_r = "M-16 300 q-20 40 10 44 L-40 372", "M16 300 q20 40 -10 44 L40 372"
    bob = "0" if pose == "sitting" else "0"

    head_cy = 110
    return f'''<g transform="translate({x:.1f} {y:.1f}) scale({scale * facing:.3f} {scale:.3f}) translate(0 -390)" id="{id_prefix}">
  <g id="{id_prefix}-body">
    <path d="{leg_l}" stroke="{c['pants']}" stroke-width="34" stroke-linecap="round" fill="none"/>
    <path d="{leg_r}" stroke="{c['pants']}" stroke-width="34" stroke-linecap="round" fill="none"/>
    <path d="M-40 380 h28" stroke="{c['shoes']}" stroke-width="16" stroke-linecap="round"/>
    <path d="M40 380 h28" stroke="{c['shoes']}" stroke-width="16" stroke-linecap="round"/>
    <path d="M-46 168 q46 -18 92 0 l14 118 q-60 22 -120 0 Z" fill="{c['shirt']}"/>
    <path d="M-46 168 q46 -18 92 0 l4 30 q-50 16 -100 0 Z" fill="{c['accent']}" opacity="0.85"/>
    <path d="{arm_l}" stroke="{c['shirt']}" stroke-width="26" stroke-linecap="round" fill="none"/>
    <path d="{arm_r}" stroke="{c['shirt']}" stroke-width="26" stroke-linecap="round" fill="none"/>
    <circle cx="-46" cy="252" r="13" fill="{c['skin']}"/>
    <circle cx="46" cy="{120 if pose in ('waving', 'happy') else 252}" r="13" fill="{c['skin']}"/>
  </g>
  <g id="{id_prefix}-head" transform="translate(0 {bob})">
    <rect x="-12" y="152" width="24" height="22" fill="{c['skin']}"/>
    <ellipse cx="0" cy="{head_cy}" rx="52" ry="58" fill="{c['skin']}"/>
    {_hair(hair_style, 0, head_cy - 10, 52, c['hair'])}
    {_eyes(0, head_cy + 2, expression, ink)}
    {_mouth(0, head_cy + 32, expression, ink)}
    <ellipse cx="-32" cy="{head_cy + 22}" rx="7" ry="4" fill="#e88a8a" opacity="0.45"/>
    <ellipse cx="32" cy="{head_cy + 22}" rx="7" ry="4" fill="#e88a8a" opacity="0.45"/>
  </g>
</g>'''


# --- scenery ---------------------------------------------------------------

def sun(x: float, y: float, r: float, color: str) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" opacity="0.9"/><circle cx="{x}" cy="{y}" r="{r*1.6}" fill="{color}" opacity="0.12"/>'


def moon(x: float, y: float, r: float, color: str) -> str:
    return (
        f'<path d="M{x} {y-r} a{r} {r} 0 1 0 {r*0.9} {r*1.55} a{r*0.8} {r*0.8} 0 1 1 -{r*0.9} -{r*1.55} Z" fill="{color}" opacity="0.9"/>'
        f'<circle cx="{x}" cy="{y}" r="{r*1.8}" fill="{color}" opacity="0.08"/>'
    )


def cloud(x: float, y: float, s: float, color: str, opacity: float = 0.2) -> str:
    return (
        f'<g transform="translate({x} {y}) scale({s})" opacity="{opacity}" fill="{color}">'
        f'<ellipse cx="0" cy="0" rx="70" ry="26"/><ellipse cx="-40" cy="-8" rx="40" ry="22"/>'
        f'<ellipse cx="34" cy="-12" rx="44" ry="26"/></g>'
    )


def mountain(x: float, base_y: float, width: float, height: float, color: str, opacity: float = 1) -> str:
    return (
        f'<path d="M{x} {base_y} L{x + width/2} {base_y - height} L{x + width} {base_y} Z" '
        f'fill="{color}" opacity="{opacity}"/>'
        f'<path d="M{x + width/2 - width*0.12} {base_y - height*0.76} L{x + width/2} {base_y - height} '
        f'L{x + width/2 + width*0.12} {base_y - height*0.76} L{x + width/2 + width*0.04} {base_y - height*0.8} '
        f'L{x + width/2 - width*0.05} {base_y - height*0.82} Z" fill="#ffffff" opacity="0.35"/>'
    )


def tree(x: float, y: float, s: float, trunk: str, leaf: str) -> str:
    return (
        f'<g transform="translate({x} {y}) scale({s})">'
        f'<rect x="-6" y="-70" width="12" height="70" fill="{trunk}" rx="4"/>'
        f'<circle cx="0" cy="-96" r="42" fill="{leaf}"/><circle cx="-28" cy="-72" r="30" fill="{leaf}" opacity="0.9"/>'
        f'<circle cx="28" cy="-74" r="32" fill="{leaf}" opacity="0.95"/></g>'
    )


def skyline(x: float, base_y: float, width: float, color: str, seed: int = 3) -> str:
    import random

    rng = random.Random(seed)
    parts = [f'<g fill="{color}">']
    bx = x
    while bx < x + width:
        w = rng.uniform(36, 90)
        h = rng.uniform(60, 220)
        parts.append(f'<rect x="{bx:.0f}" y="{base_y - h:.0f}" width="{w:.0f}" height="{h:.0f}"/>')
        for wy in range(int(base_y - h + 14), int(base_y - 10), 26):
            for wx in range(int(bx + 8), int(bx + w - 8), 18):
                if rng.random() > 0.55:
                    parts.append(f'<rect x="{wx}" y="{wy}" width="6" height="9" fill="#ffd98a" opacity="0.55"/>')
        bx += w + rng.uniform(6, 18)
    parts.append("</g>")
    return "".join(parts)


def car(x: float, y: float, s: float, body: str, accent: str) -> str:
    return (
        f'<g transform="translate({x} {y}) scale({s})">'
        f'<path d="M-70 0 q4 -34 34 -38 l20 -20 q34 -8 58 8 l24 14 q26 6 26 36 Z" fill="{body}"/>'
        f'<path d="M-28 -38 l14 -16 q26 -6 44 6 l12 10 Z" fill="{accent}" opacity="0.85"/>'
        f'<circle cx="-36" cy="4" r="16" fill="#14141c"/><circle cx="-36" cy="4" r="7" fill="#8a93a8"/>'
        f'<circle cx="44" cy="4" r="16" fill="#14141c"/><circle cx="44" cy="4" r="7" fill="#8a93a8"/>'
        f'</g>'
    )


def heart(x: float, y: float, s: float, color: str, opacity: float = 1) -> str:
    return (
        f'<path transform="translate({x} {y}) scale({s})" '
        f'd="M0 6 C-18 -10 -34 8 0 32 C34 8 18 -10 0 6 Z" fill="{color}" opacity="{opacity}"/>'
    )


def star(x: float, y: float, s: float, color: str, opacity: float = 1) -> str:
    return (
        f'<path transform="translate({x} {y}) scale({s})" opacity="{opacity}" fill="{color}" '
        f'd="M0 -16 L4.7 -5.2 L16 0 L4.7 5.2 L0 16 L-4.7 5.2 L-16 0 L-4.7 -5.2 Z"/>'
    )


def sparkle(x: float, y: float, s: float, color: str, opacity: float = 0.8) -> str:
    return star(x, y, s, color, opacity)


def speech_bubble(x: float, y: float, w: float, h: float, tail: str, fill: str, text_svg: str, id: str = "") -> str:
    tail_path = {
        "left": f"M{x + 24} {y + h - 1} l-18 26 l34 -26 Z",
        "right": f"M{x + w - 24} {y + h - 1} l18 26 l-34 -26 Z",
        "bottom": f"M{x + w/2 - 14} {y + h - 1} l14 26 l14 -26 Z",
    }.get(tail, "")
    return (
        f'<g id="{id}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="28" fill="{fill}"/>'
        f'<path d="{tail_path}" fill="{fill}"/>{text_svg}</g>'
    )


def phone_frame(x: float, y: float, w: float, h: float, palette: dict) -> str:
    return (
        f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="54" fill="{palette["card"]}" '
        f'stroke="{palette["muted"]}" stroke-opacity="0.35" stroke-width="3"/>'
        f'<rect x="{x + 14}" y="{y + 44}" width="{w - 28}" height="{h - 74}" rx="34" fill="{palette["bg1"]}"/>'
        f'<rect x="{x + w/2 - 46}" y="{y + 16}" width="92" height="14" rx="7" fill="{palette["card"]}"/></g>'
    )


def chat_bubble(x: float, y: float, w: float, text_svg: str, fill: str, side: str = "left", id: str = "") -> str:
    h = 84
    return (
        f'<g id="{id}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="26" '
        f'fill="{fill}" opacity="0.95"/>{text_svg}</g>'
    )


ICON_PATHS = {
    "heart": "M12 21 C4 14 1 9 4 5.5 C7 2 12 5 12 8 C12 5 17 2 20 5.5 C23 9 20 14 12 21 Z",
    "star": "M12 2 L15 9 L22 9.5 L16.5 14 L18.5 21 L12 17 L5.5 21 L7.5 14 L2 9.5 L9 9 Z",
    "calendar": "M4 5 h16 v16 h-16 Z M4 9 h16 M8 2 v5 M16 2 v5",
    "camera": "M3 8 h5 l2 -3 h4 l2 3 h5 v12 h-18 Z M12 17 a4 4 0 1 0 0 -8 a4 4 0 0 0 0 8",
    "pin": "M12 22 C6 15 4 11 4 8 a8 8 0 0 1 16 0 c0 3 -2 7 -8 14 Z M12 10 a2.5 2.5 0 1 0 0 -5 a2.5 2.5 0 0 0 0 5",
    "music": "M9 18 a3 3 0 1 1 -3 -3 v-10 l14 -3 v12 a3 3 0 1 1 -3 -3 V7 L9 9 Z",
    "book": "M4 4 h7 a3 3 0 0 1 3 3 v13 a3 3 0 0 0 -3 -3 H4 Z M20 4 h-7 a3 3 0 0 0 -3 3 v13 a3 3 0 0 1 3 -3 h7 Z",
    "briefcase": "M3 7 h18 v13 h-18 Z M9 7 V4 h6 v3 M3 12 h18",
    "check": "M4 12 l5 5 L20 6",
    "bulb": "M9 18 h6 M10 21 h4 M12 3 a7 7 0 0 1 4 12 c-1 1 -1 2 -1 3 H9 c0 -1 0 -2 -1 -3 a7 7 0 0 1 4 -12",
    "chart": "M4 20 V10 M10 20 V4 M16 20 V13 M22 20 V7",
    "clock": "M12 2 a10 10 0 1 0 0 20 a10 10 0 0 0 0 -20 M12 6 v6 l4 2",
    "plane": "M2 13 L22 3 L14 21 L11 14 Z",
    "mail": "M2 5 h20 v14 h-20 Z M2 6 l10 8 L22 6",
    "gift": "M3 8 h18 v13 h-18 Z M3 8 V5 h18 v3 M12 5 v16 M7 5 a2.5 2.5 0 1 1 5 0 M17 5 a2.5 2.5 0 1 0 -5 0",
    "home": "M3 11 L12 3 L21 11 M5 10 V21 H19 V10",
    "user": "M12 12 a4.5 4.5 0 1 0 0 -9 a4.5 4.5 0 0 0 0 9 M4 21 a8 8 0 0 1 16 0",
    "sparkle": "M12 2 L14 9 L21 12 L14 15 L12 22 L10 15 L3 12 L10 9 Z",
}


def icon(name: str, x: float, y: float, size: float, color: str, stroke_width: float = 2.0, opacity: float = 1) -> str:
    path = ICON_PATHS.get(name, ICON_PATHS["star"])
    fill = "none"
    scale = size / 24
    if name in ("heart", "star", "sparkle"):
        fill = color
    return (
        f'<g transform="translate({x} {y}) scale({scale})" opacity="{opacity}">'
        f'<path d="{path}" fill="{fill}" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round"/></g>'
    )


def icon_disc(x: float, y: float, r: float, bg: str, fg: str, name: str) -> str:
    return (
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="{bg}" opacity="0.9"/>'
        + icon(name, x - r * 0.5, y - r * 0.5, r, fg)
    )
