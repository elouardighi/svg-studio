"""Scene templates: turn a plan scene into an editable layered scene document.

Each template returns {"layers", "background", "tracks", "meta"}. Layouts are
resolution-independent: sizes derive from min(width, height) and margins from width,
so 16:9, 9:16 and 1:1 all compose correctly.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.services.svg import animation as anim
from app.services.svg.components import (
    car,
    character,
    cloud,
    heart,
    icon,
    icon_disc,
    moon,
    mountain,
    phone_frame,
    skyline,
    sparkle,
    speech_bubble,
    star,
    sun,
    tree,
)
from app.services.svg.document import SceneBuilder, decoration_svg, esc, text_block, wrap_text
from app.services.svg.tokens import FONTS, mood_accent, palette_for


@dataclass
class SceneContext:
    scene: dict
    palette: dict
    width: int = 1920
    height: int = 1080
    style: str = "dreamy"
    duration: float = 6.0
    characters: list[dict] = field(default_factory=list)
    series: dict = field(default_factory=dict)

    @property
    def s(self) -> float:
        return min(self.width, self.height) / 1080

    @property
    def portrait(self) -> bool:
        return self.height > self.width

    @property
    def data(self) -> dict:
        return self.scene.get("data") or {}

    def text(self, key: str, fallback: str = "") -> str:
        return str(self.scene.get(key) or self.data.get(key) or fallback)

    def chars(self, n: int = 1) -> list[dict]:
        chosen = self.data.get("characters") or []
        out = []
        for i in range(n):
            spec = chosen[i] if i < len(chosen) and isinstance(chosen[i], dict) else {}
            name = spec.get("name") or (self.characters[i]["name"] if i < len(self.characters) else "")
            match = next((c for c in self.characters if c.get("name", "").lower() == str(name).lower()), None)
            if match is None and self.characters:
                match = self.characters[i % len(self.characters)]
            out.append({**(match or {}), **{k: v for k, v in spec.items() if v}, "name": name or (match or {}).get("name", f"Character {i+1}")})
        return out


def _palette(ctx: SceneContext) -> dict:
    pal = dict(ctx.palette)
    accent = mood_accent(ctx.scene.get("mood", ""), pal)
    pal["accent"] = accent
    return pal


def _bg(ctx: SceneContext, sb: SceneBuilder, decoration: str = "particles", angle: int = 135) -> None:
    pal = _palette(ctx)
    sb.set_background("gradient", decoration)
    sb.add("bg", f'<rect width="{ctx.width}" height="{ctx.height}" fill="url(#bg-grad)"/>'
                 f'<rect width="{ctx.width}" height="{ctx.height}" fill="url(#bg-glow)"/>'
                 + decoration_svg(decoration, ctx.width, ctx.height, pal, seed=len(ctx.scene.get("id", "x"))),
           name="Background", kind="background", locked=True)
    sb.meta["defs"] = (
        f'<linearGradient id="bg-grad" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{pal["bg1"]}"/><stop offset="55%" stop-color="{pal["bg2"]}"/>'
        f'<stop offset="100%" stop-color="{pal["bg3"]}"/></linearGradient>'
        f'<radialGradient id="bg-glow" cx="50%" cy="38%" r="62%">'
        f'<stop offset="0%" stop-color="{pal["glow"]}" stop-opacity="0.30"/>'
        f'<stop offset="100%" stop-color="{pal["glow"]}" stop-opacity="0"/></radialGradient>'
    )


def _fit(text: str, base: float, width: float, factor: float = 0.54, minimum: float = 18) -> float:
    if not text:
        return base
    return max(minimum, min(base, width / max(1, len(text)) / factor))


def _heading(ctx: SceneContext, sb: SceneBuilder, text: str, y: float, size: float | None = None, layer_id: str = "heading", color: str | None = None, anchor: str = "start", x: float | None = None) -> float:
    pal = _palette(ctx)
    margin = ctx.width * 0.08
    x = margin if x is None else x
    size = size or 64 * ctx.s
    size = _fit(text, size, ctx.width - 2 * margin if anchor == "start" else ctx.width * 0.8)
    sb.add(layer_id, text_block(text, x, y, size, fill=color or pal["ink"], weight=700, anchor=anchor, family="display", max_chars=64), name="Heading", kind="text", origin=(ctx.width / 2, y))
    return y + size * 1.3


def _kicker(ctx: SceneContext, sb: SceneBuilder, text: str, y: float, x: float | None = None, anchor: str = "start") -> None:
    pal = _palette(ctx)
    margin = ctx.width * 0.08
    x = margin if x is None else x
    sb.add("kicker", text_block(text.upper(), x, y, 22 * ctx.s, fill=pal["accent2"], weight=600, anchor=anchor, letter_spacing=4, max_chars=80), name="Kicker", kind="text")


def _chip(ctx: SceneContext, sb: SceneBuilder, text: str, x: float, y: float) -> None:
    pal = _palette(ctx)
    w = max(150 * ctx.s, len(text) * 13 * ctx.s + 44)
    sb.add("chip", f'<rect x="{x}" y="{y}" width="{w}" height="{44 * ctx.s}" rx="{22 * ctx.s}" fill="{pal["accent"]}" opacity="0.16"/>'
                   + text_block(text, x + 22 * ctx.s, y + 30 * ctx.s, 19 * ctx.s, fill=pal["accent"], weight=600, max_chars=60),
           name="Chip", kind="shape")


def _divider(ctx: SceneContext, sb: SceneBuilder, x: float, y: float, width: float, layer_id: str = "divider") -> None:
    pal = _palette(ctx)
    sb.add(layer_id, f'<path id="{layer_id}-path" d="M{x} {y} H{x + width}" stroke="{pal["accent"]}" stroke-width="{5 * ctx.s}" stroke-linecap="round" fill="none"/>', name="Divider", kind="shape", origin=(x, y))


def _scene_bg_landscape(ctx: SceneContext, sb: SceneBuilder, horizon: float | None = None) -> None:
    pal = _palette(ctx)
    w, h = ctx.width, ctx.height
    horizon = horizon if horizon is not None else h * 0.72
    sb.add("sun", moon(w * 0.82, h * 0.2, 46 * ctx.s, "#ffe7b3") if ctx.scene.get("mood") in ("dark", "mystery") else sun(w * 0.82, h * 0.2, 52 * ctx.s, "#ffd98a"), name="Sun", kind="shape")
    sb.add("clouds", cloud(w * 0.18, h * 0.16, ctx.s * 1.2, "#ffffff", 0.10) + cloud(w * 0.62, h * 0.1, ctx.s * 0.8, "#ffffff", 0.08), name="Clouds", kind="shape")
    sb.add("mountains-far", mountain(-w * 0.1, horizon, w * 0.7, h * 0.32, pal["bg3"], 0.85) + mountain(w * 0.45, horizon, w * 0.8, h * 0.38, pal["bg3"], 0.9), name="Mountains far", kind="shape")
    sb.add("mountains-near", mountain(w * 0.2, horizon, w * 0.6, h * 0.22, pal["bg2"]) + mountain(w * 0.6, horizon, w * 0.55, h * 0.18, pal["bg2"]), name="Mountains near", kind="shape")
    sb.add("ground", f'<path d="M0 {horizon} Q {w*0.5} {horizon - 24} {w} {horizon} L {w} {h} L 0 {h} Z" fill="{pal["bg1"]}"/>', name="Ground", kind="shape")
    sb.add("trees", tree(w * 0.08, horizon + 12, ctx.s * 0.9, "#2a1a12", "#1f3d2b") + tree(w * 0.16, horizon + 6, ctx.s * 0.65, "#2a1a12", "#24452f"), name="Trees", kind="shape")


TEMPLATES: dict[str, callable] = {}


def template(scene_type: str):
    def register(fn):
        TEMPLATES[scene_type] = fn
        return fn
    return register


# ===========================================================================
# Templates
# ===========================================================================

@template("title")
def t_title(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "stars")
    w, h = ctx.width, ctx.height
    title = ctx.text("on_screen_text") or ctx.text("title") or "Untitled"
    subtitle = ctx.data.get("subtitle") or ""
    center_x = w / 2
    title_size = _fit(title, 110 * ctx.s, w * 0.82, factor=0.56, minimum=40)
    y = h * 0.46
    _kicker(ctx, sb, ctx.data.get("kicker") or "SVG STUDIO PRESENTS", y - title_size * 1.6, x=center_x, anchor="middle")
    sb.add("title", text_block(title, center_x, y, title_size, fill=pal["ink"], weight=700, anchor="middle", family="display", max_chars=42), name="Title", kind="text", origin=(center_x, y))
    if subtitle:
        sb.add("subtitle", text_block(subtitle, center_x, y + title_size * 0.9, 34 * ctx.s, fill=pal["muted"], anchor="middle", max_chars=72), name="Subtitle", kind="text")
    _divider(ctx, sb, center_x - w * 0.09, y + title_size * 1.25, w * 0.18, "underline")
    sb.add("ornament-l", star(center_x - w * 0.135, y + title_size * 1.25 - 3 * ctx.s, 1.1 * ctx.s, pal["accent2"], 0.8), name="Ornament", kind="shape")
    sb.add("ornament-r", star(center_x + w * 0.135, y + title_size * 1.25 - 3 * ctx.s, 1.1 * ctx.s, pal["accent2"], 0.8), name="Ornament", kind="shape")
    tracks = [
        anim.fade_in("kicker", 0, 0.6),
        anim.scale_in("title", 0.15, 0.9, 0.85),
        anim.fade_in("title", 0.15, 0.7),
        anim.draw_on("underline", 0.7, 0.8),
        anim.slide_in("subtitle", 1.0, 0.7, "up", 24),
        anim.fade_in("subtitle", 1.0, 0.7),
        anim.fade_in("ornament-l", 1.3, 0.5),
        anim.fade_in("ornament-r", 1.45, 0.5),
    ]
    sb.meta["template"] = "title"
    doc = sb.build(ctx.duration, {"type": "fade", "duration": 0.6})
    return {"document": doc, "tracks": tracks}


@template("text_card")
def t_text_card(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "grid")
    w, h = ctx.width, ctx.height
    margin = w * 0.1
    heading = ctx.text("title") or ctx.text("on_screen_text") or "A thought"
    body = ctx.data.get("body") or ctx.scene.get("narration") or ""
    y = h * 0.32
    _kicker(ctx, sb, ctx.data.get("kicker") or "CHAPTER", y)
    y = _heading(ctx, sb, heading, y + 76 * ctx.s, 72 * ctx.s)
    sb.add("body", text_block(body, margin, y + 18 * ctx.s, 32 * ctx.s, fill=pal["muted"], line_height=1.5, max_chars=int((w - 2 * margin) / (32 * ctx.s * 0.54)), word_ids=True, id_prefix="body"), name="Body", kind="text")
    sb.add("accent-bar", f'<rect x="{margin - 26 * ctx.s}" y="{h * 0.30}" width="{5 * ctx.s}" height="{h * 0.42}" rx="3" fill="{pal["accent"]}" opacity="0.7"/>', name="Accent bar", kind="shape")
    word_lines = wrap_text(body, int((w - 2 * margin) / (32 * ctx.s * 0.54)))
    tracks = [anim.fade_in("kicker", 0, 0.5), anim.slide_in("heading", 0.1, 0.7), anim.fade_in("heading", 0.1, 0.7),
              anim.fade_in("accent-bar", 0.2, 0.8),
              *anim.typewriter_words("body", [len(line.split()) for line in word_lines], 0.6, 0.08)]
    sb.meta["template"] = "text_card"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.5}), "tracks": tracks}


@template("quote")
def t_quote(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "bokeh")
    w, h = ctx.width, ctx.height
    quote = ctx.data.get("quote") or ctx.scene.get("narration") or ctx.text("on_screen_text") or ""
    author = ctx.data.get("author") or ""
    cx = w / 2
    quote_size = _fit(quote, 54 * ctx.s, w * 0.72, factor=0.54, minimum=26)
    sb.add("quote-mark", text_block("“", cx, h * 0.3, 180 * ctx.s, fill=pal["accent"], anchor="middle", family="display"), name="Quote mark", kind="text")
    sb.add("quote", text_block(quote, cx, h * 0.44, quote_size, fill=pal["ink"], anchor="middle", family="display", line_height=1.35, max_chars=int(w * 0.72 / (quote_size * 0.5))), name="Quote", kind="text", origin=(cx, h * 0.44))
    if author:
        sb.add("author", text_block(f"— {author}", cx, h * 0.68, 28 * ctx.s, fill=pal["muted"], anchor="middle"), name="Author", kind="text")
        _divider(ctx, sb, cx - 60 * ctx.s, h * 0.62, 120 * ctx.s, "quote-line")
    tracks = [anim.fade_in("quote-mark", 0, 0.6), anim.scale_in("quote-mark", 0, 0.8, 0.7),
              anim.fade_in("quote", 0.2, 1.0), anim.slide_in("quote", 0.2, 0.9, "up", 30)]
    if author:
        tracks += [anim.draw_on("quote-line", 0.8, 0.6), anim.fade_in("author", 1.0, 0.6)]
    sb.meta["template"] = "quote"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.5}), "tracks": tracks}


@template("bullet_list")
def t_bullet_list(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "particles")
    w, h = ctx.width, ctx.height
    margin = w * 0.1
    heading = ctx.text("title") or "Key moments"
    bullets = ctx.data.get("bullets") or [b for b in str(ctx.scene.get("narration") or "").split(".") if b.strip()][:4] or ["A moment worth remembering"]
    y = _heading(ctx, sb, heading, h * 0.2, 62 * ctx.s)
    row_h = min(96 * ctx.s, (h * 0.66) / max(1, len(bullets)))
    tracks = [anim.slide_in("heading", 0, 0.7), anim.fade_in("heading", 0, 0.7)]
    for i, bullet in enumerate(bullets[:6]):
        text = bullet.get("text") if isinstance(bullet, dict) else str(bullet)
        by = y + 40 * ctx.s + i * row_h
        sb.add(f"row-{i}", f'<g><rect x="{margin}" y="{by - 30 * ctx.s}" width="{w - 2 * margin}" height="{row_h - 14 * ctx.s}" rx="{22 * ctx.s}" fill="{pal["card"]}" opacity="0.55"/>'
                          + icon_disc(margin + 44 * ctx.s, by + 2 * ctx.s, 22 * ctx.s, pal["accent"], pal["bg1"], "check")
                          + text_block(text, margin + 92 * ctx.s, by + 12 * ctx.s, 30 * ctx.s, fill=pal["card_ink"], max_chars=int((w - 2 * margin - 110 * ctx.s) / (30 * ctx.s * 0.52)))
                          + f'<text x="{w - margin - 24 * ctx.s}" y="{by + 10 * ctx.s}" font-family="{FONTS["mono"]}" font-size="{18 * ctx.s}" fill="{pal["muted"]}" text-anchor="end">0{i + 1}</text></g>',
                name=f"Item {i + 1}", kind="group")
        tracks += [anim.slide_in(f"row-{i}", 0.3 + i * 0.15, 0.6, "up", 40), anim.fade_in(f"row-{i}", 0.3 + i * 0.15, 0.6)]
    sb.meta["template"] = "bullet_list"
    return {"document": sb.build(ctx.duration, {"type": "slide", "duration": 0.4}), "tracks": tracks}


@template("timeline")
def t_timeline(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "stars")
    w, h = ctx.width, ctx.height
    margin = w * 0.1
    events = ctx.data.get("events") or []
    if not events:
        events = [{"date": "", "label": l} for l in str(ctx.scene.get("narration") or "").split(".") if l.strip()][:4] or [{"date": "01", "label": "The beginning"}]
    heading = ctx.text("title") or "The journey"
    _heading(ctx, sb, heading, h * 0.18, 60 * ctx.s)
    tracks = [anim.fade_in("heading", 0, 0.6), anim.slide_in("heading", 0, 0.7)]
    if ctx.portrait:
        line_x = margin + 30 * ctx.s
        sb.add("line", f'<path id="line-path" d="M{line_x} {h * 0.28} V {h * 0.9}" stroke="{pal["accent"]}" stroke-width="{4 * ctx.s}" stroke-linecap="round"/>', name="Timeline", kind="shape")
        tracks.append(anim.draw_on("line", 0.2, 1.2))
        for i, ev in enumerate(events[:6]):
            ey = h * 0.32 + i * h * 0.1
            sb.add(f"event-{i}", f'<circle cx="{line_x}" cy="{ey}" r="{13 * ctx.s}" fill="{pal["accent"]}"/>'
                                  + text_block(ev.get("date", ""), line_x + 40 * ctx.s, ey - 4 * ctx.s, 20 * ctx.s, fill=pal["accent2"], weight=600)
                                  + text_block(ev.get("label", ""), line_x + 40 * ctx.s, ey + 34 * ctx.s, 30 * ctx.s, fill=pal["ink"], max_chars=44),
                    name=f"Event {i + 1}", kind="group")
            tracks += [anim.fade_in(f"event-{i}", 0.5 + i * 0.2, 0.5), anim.slide_in(f"event-{i}", 0.5 + i * 0.2, 0.5, "right", 24)]
    else:
        line_y = h * 0.53
        sb.add("line", f'<path id="line-path" d="M{margin} {line_y} H{w - margin}" stroke="{pal["accent"]}" stroke-width="{4 * ctx.s}" stroke-linecap="round"/>', name="Timeline", kind="shape")
        tracks.append(anim.draw_on("line", 0.2, 1.2))
        n = max(1, min(6, len(events)))
        step = (w - 2 * margin) / max(1, n - 1)
        for i, ev in enumerate(events[:6]):
            ex = margin + i * step
            above = i % 2 == 0
            ey = line_y - (70 if above else -70) * ctx.s
            sb.add(f"event-{i}", f'<circle cx="{ex}" cy="{line_y}" r="{13 * ctx.s}" fill="{pal["accent"]}"/>'
                                  + text_block(ev.get("date", ""), ex, ey - 24 * ctx.s, 22 * ctx.s, fill=pal["accent2"], weight=600, anchor="middle")
                                  + text_block(ev.get("label", ""), ex, ey + 10 * ctx.s, 26 * ctx.s, fill=pal["ink"], anchor="middle", max_chars=20),
                    name=f"Event {i + 1}", kind="group", origin=(ex, line_y))
            tracks += [anim.scale_in(f"event-{i}", 0.5 + i * 0.18, 0.5, 0.4), anim.fade_in(f"event-{i}", 0.5 + i * 0.18, 0.4)]
    sb.meta["template"] = "timeline"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("chart")
def t_chart(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "grid")
    w, h = ctx.width, ctx.height
    margin = w * 0.1
    chart = ctx.data.get("chart") or {}
    labels = chart.get("labels") or []
    values = chart.get("values") or []
    if not values:
        values = [40, 65, 52, 80, 72]
        labels = labels or ["One", "Two", "Three", "Four", "Five"]
    unit = chart.get("unit", "")
    heading = ctx.text("title") or "By the numbers"
    _heading(ctx, sb, heading, h * 0.18, 60 * ctx.s)
    tracks = [anim.fade_in("heading", 0, 0.6)]
    if chart.get("kind") == "donut" and values:
        total = sum(values) or 1
        cx, cy, r = w / 2, h * 0.56, min(w, h) * 0.22
        circumference = 6.2832 * r
        offset = 0.0
        colors = [pal["accent"], pal["accent2"], pal["muted"], pal["ink"]]
        for i, value in enumerate(values[:4]):
            seg = circumference * (value / total)
            color = colors[i % len(colors)]
            sb.add(f"seg-{i}", f'<circle id="seg-{i}-arc" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{48 * ctx.s}" '
                                f'stroke-dasharray="{seg:.1f} {circumference:.1f}" stroke-dashoffset="{-offset:.1f}" transform="rotate(-90 {cx} {cy})" stroke-linecap="butt"/>',
                    name=f"Segment {i + 1}", kind="shape")
            tracks.append(anim.draw_on(f"seg-{i}", 0.3 + i * 0.2, 0.8))
            offset += seg
        sb.add("donut-label", text_block(str(sum(values)), cx, cy + 12 * ctx.s, 64 * ctx.s, fill=pal["ink"], weight=700, anchor="middle"), name="Total", kind="text")
        legend = "  ·  ".join(f"{labels[i] if i < len(labels) else f'Series {i+1}'}" for i in range(min(4, len(values))))
        sb.add("legend", text_block(legend, cx, cy + r + 70 * ctx.s, 22 * ctx.s, fill=pal["muted"], anchor="middle"), name="Legend", kind="text")
    else:
        chart_h = h * 0.46
        base_y = h * 0.78
        max_v = max(values) or 1
        slot = (w - 2 * margin) / max(1, len(values))
        bar_w = slot * 0.46
        for i, value in enumerate(values[:8]):
            bar_h = chart_h * (value / max_v)
            bx = margin + slot * i + (slot - bar_w) / 2
            color = pal["accent"] if i % 2 == 0 else pal["accent2"]
            sb.add(f"bar-{i}", f'<rect id="bar-{i}-rect" x="{bx}" y="{base_y - bar_h}" width="{bar_w}" height="{bar_h}" rx="{10 * ctx.s}" fill="{color}" opacity="0.92"/>'
                                + text_block(str(value) + unit, bx + bar_w / 2, base_y - bar_h - 16 * ctx.s, 22 * ctx.s, fill=pal["ink"], anchor="middle", weight=600)
                                + text_block(labels[i] if i < len(labels) else "", bx + bar_w / 2, base_y + 34 * ctx.s, 20 * ctx.s, fill=pal["muted"], anchor="middle", max_chars=14),
                    name=f"Bar {i + 1}", kind="group", origin=(bx + bar_w / 2, base_y))
            tracks += [anim.scale_in(f"bar-{i}", 0.3 + i * 0.1, 0.6, 0.1)]
        sb.add("axis", f'<line x1="{margin}" y1="{base_y}" x2="{w - margin}" y2="{base_y}" stroke="{pal["muted"]}" stroke-opacity="0.4" stroke-width="2"/>', name="Axis", kind="shape")
    sb.meta["template"] = "chart"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("comparison")
def t_comparison(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "bokeh")
    w, h = ctx.width, ctx.height
    margin = w * 0.08
    left = ctx.data.get("left") or {"title": "Before", "items": ["What was"]}
    right = ctx.data.get("right") or {"title": "After", "items": ["What is"]}
    heading = ctx.text("title") or "Then and now"
    _heading(ctx, sb, heading, h * 0.16, 58 * ctx.s, anchor="middle", x=w / 2)
    tracks = [anim.fade_in("heading", 0, 0.6)]
    if ctx.portrait:
        cards = [(left, h * 0.26, pal["card"], pal["muted"], "left"), (right, h * 0.56, pal["accent"], pal["bg1"], "right")]
        card_w, card_h = w - 2 * margin, h * 0.26
    else:
        cards = [(left, h * 0.3, pal["card"], pal["muted"], "left"), (right, h * 0.3, pal["accent"], pal["bg1"], "right")]
        card_w, card_h = (w - 3 * margin) / 2, h * 0.56
    for idx, (card, cy, fill, ink, side) in enumerate(cards):
        cx = margin + idx * (card_w + margin) if not ctx.portrait else margin
        items = card.get("items") or []
        svg = [f'<rect x="{cx}" y="{cy}" width="{card_w}" height="{card_h}" rx="{28 * ctx.s}" fill="{fill}" opacity="0.92"/>']
        svg.append(text_block(card.get("title", ""), cx + 36 * ctx.s, cy + 62 * ctx.s, 34 * ctx.s, fill=ink, weight=700, family="display"))
        for j, item in enumerate(items[:5]):
            svg.append(icon("check" if side == "right" else "star", cx + 34 * ctx.s, cy + 96 * ctx.s + j * 52 * ctx.s, 20 * ctx.s, ink, opacity=0.8))
            svg.append(text_block(str(item), cx + 72 * ctx.s, cy + 112 * ctx.s + j * 52 * ctx.s, 24 * ctx.s, fill=ink, max_chars=int((card_w - 100 * ctx.s) / (24 * ctx.s * 0.52))))
        sb.add(f"card-{idx}", "".join(svg), name=f"Card {idx + 1}", kind="group", origin=(cx + card_w / 2, cy + card_h / 2))
        tracks += [anim.slide_in(f"card-{idx}", 0.2 + idx * 0.25, 0.7, "left" if idx == 0 else "right", 60), anim.fade_in(f"card-{idx}", 0.2 + idx * 0.25, 0.7)]
    if not ctx.portrait:
        sb.add("vs", f'<circle cx="{w / 2}" cy="{h * 0.58}" r="{36 * ctx.s}" fill="{pal["accent2"]}"/>'
                     + text_block("VS", w / 2, h * 0.58 + 10 * ctx.s, 24 * ctx.s, fill=pal["bg1"], weight=700, anchor="middle"), name="VS", kind="shape")
        tracks.append(anim.scale_in("vs", 0.8, 0.5, 0.2))
    sb.meta["template"] = "comparison"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("diagram")
def t_diagram(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "grid")
    w, h = ctx.width, ctx.height
    center = ctx.data.get("center") or ctx.text("title") or "The idea"
    nodes = ctx.data.get("nodes") or ["First", "Second", "Third", "Fourth"]
    cx, cy = w / 2, h * 0.58
    _heading(ctx, sb, ctx.text("title") or "How it fits together", h * 0.18, 56 * ctx.s, anchor="middle", x=cx)
    tracks = [anim.fade_in("heading", 0, 0.6)]
    r = min(w, h) * 0.27
    for i, node in enumerate(nodes[:6]):
        import math

        angle = -math.pi / 2 + i * (2 * math.pi / max(1, len(nodes[:6])))
        nx, ny = cx + math.cos(angle) * r * 1.4, cy + math.sin(angle) * r
        sb.add(f"link-{i}", f'<line id="link-{i}-line" x1="{cx}" y1="{cy}" x2="{nx}" y2="{ny}" stroke="{pal["accent"]}" stroke-width="{2.5 * ctx.s}" stroke-opacity="0.5" stroke-dasharray="8 6"/>', name=f"Link {i + 1}", kind="shape")
        sb.add(f"node-{i}", f'<rect x="{nx - 100 * ctx.s}" y="{ny - 30 * ctx.s}" width="{200 * ctx.s}" height="{60 * ctx.s}" rx="{30 * ctx.s}" fill="{pal["card"]}" stroke="{pal["accent2"]}" stroke-opacity="0.4"/>'
                             + text_block(str(node.get("label") if isinstance(node, dict) else node), nx, ny + 8 * ctx.s, 22 * ctx.s, fill=pal["ink"], anchor="middle", max_chars=22),
                name=f"Node {i + 1}", kind="group", origin=(nx, ny))
        tracks += [anim.fade_in(f"link-{i}", 0.3 + i * 0.12, 0.5), anim.scale_in(f"node-{i}", 0.5 + i * 0.12, 0.45, 0.5)]
    sb.add("center", f'<circle cx="{cx}" cy="{cy}" r="{104 * ctx.s}" fill="{pal["accent"]}" opacity="0.16"/>'
                     f'<circle cx="{cx}" cy="{cy}" r="{80 * ctx.s}" fill="{pal["accent"]}"/>'
                     + text_block(center, cx, cy + 9 * ctx.s, _fit(center, 24 * ctx.s, 140 * ctx.s, 0.5, 12), fill=pal["bg1"], weight=700, anchor="middle", max_chars=16),
            name="Center", kind="group", origin=(cx, cy))
    tracks.append(anim.scale_in("center", 0.1, 0.7, 0.4))
    sb.meta["template"] = "diagram"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("checklist")
def t_checklist(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "particles")
    w, h = ctx.width, ctx.height
    margin = w * 0.12
    items = ctx.data.get("items") or [{"label": l.strip()} for l in str(ctx.scene.get("narration") or "").split(".") if l.strip()][:4] or [{"label": "First step"}]
    _heading(ctx, sb, ctx.text("title") or "The plan", h * 0.18, 58 * ctx.s)
    tracks = [anim.fade_in("heading", 0, 0.6)]
    row_h = min(90 * ctx.s, h * 0.6 / max(1, len(items)))
    for i, item in enumerate(items[:6]):
        label = item.get("label") if isinstance(item, dict) else str(item)
        done = item.get("done", True) if isinstance(item, dict) else True
        y = h * 0.3 + i * row_h
        box = f'<rect x="{margin}" y="{y - 26 * ctx.s}" width="{34 * ctx.s}" height="{34 * ctx.s}" rx="{9 * ctx.s}" fill="{"none" if not done else pal["accent"]}" stroke="{pal["accent"]}" stroke-width="2"/>'
        check = f'<path id="check-{i}-path" d="M{margin + 9 * ctx.s} {y - 9 * ctx.s} l{8 * ctx.s} {8 * ctx.s} l{14 * ctx.s} -{16 * ctx.s}" stroke="{pal["bg1"]}" stroke-width="{3.5 * ctx.s}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>' if done else ""
        sb.add(f"item-{i}", box + check + text_block(label, margin + 56 * ctx.s, y, 28 * ctx.s, fill=pal["ink"], max_chars=int((w - margin - 56 * ctx.s) / (28 * ctx.s * 0.52))), name=f"Item {i + 1}", kind="group")
        tracks += [anim.fade_in(f"item-{i}", 0.25 + i * 0.15, 0.4), anim.slide_in(f"item-{i}", 0.25 + i * 0.15, 0.5, "left", 24)]
        if done:
            tracks.append(anim.draw_on(f"check-{i}", 0.5 + i * 0.15, 0.3))
    sb.meta["template"] = "checklist"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("icon_grid")
def t_icon_grid(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "bokeh")
    w, h = ctx.width, ctx.height
    icons = ctx.data.get("icons") or [
        {"icon": "heart", "label": "Love"}, {"icon": "pin", "label": "Places"},
        {"icon": "camera", "label": "Moments"}, {"icon": "music", "label": "Music"},
    ]
    _heading(ctx, sb, ctx.text("title") or "Inside this story", h * 0.16, 56 * ctx.s, anchor="middle", x=w / 2)
    cols = 2 if ctx.portrait else min(4, len(icons))
    cell_w = (w * 0.84) / cols
    cell_h = min(cell_w * 0.9, h * 0.32)
    start_x = w * 0.08 + cell_w / 2
    start_y = h * 0.3
    tracks = [anim.fade_in("heading", 0, 0.6)]
    for i, item in enumerate(icons[:8]):
        icon_name = item.get("icon", "star") if isinstance(item, dict) else "star"
        label = item.get("label", "") if isinstance(item, dict) else str(item)
        col, row = i % cols, i // cols
        cx = start_x + col * cell_w
        cy = start_y + row * cell_h
        sb.add(f"cell-{i}", f'<circle cx="{cx}" cy="{cy}" r="{cell_w * 0.3}" fill="{pal["card"]}" opacity="0.8"/>'
                            + icon(icon_name, cx - cell_w * 0.12, cy - cell_w * 0.14, cell_w * 0.24, pal["accent"] if i % 2 == 0 else pal["accent2"])
                            + text_block(label, cx, cy + cell_w * 0.33, 22 * ctx.s, fill=pal["ink"], anchor="middle", max_chars=18),
                name=label or f"Cell {i + 1}", kind="group", origin=(cx, cy))
        tracks += [anim.scale_in(f"cell-{i}", 0.2 + i * 0.1, 0.5, 0.5), anim.fade_in(f"cell-{i}", 0.2 + i * 0.1, 0.4)]
    sb.meta["template"] = "icon_grid"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("outro")
def t_outro(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "stars")
    w, h = ctx.width, ctx.height
    cx = w / 2
    text = ctx.text("on_screen_text") or "Thanks for watching"
    sub = ctx.data.get("subtitle") or "Made with SVG Studio"
    size = _fit(text, 84 * ctx.s, w * 0.8, 0.55, 36)
    sb.add("title", text_block(text, cx, h * 0.46, size, fill=pal["ink"], weight=700, anchor="middle", family="display", max_chars=36), name="Title", kind="text")
    sb.add("subtitle", text_block(sub, cx, h * 0.56, 28 * ctx.s, fill=pal["muted"], anchor="middle"), name="Subtitle", kind="text")
    sb.add("mark", f'<circle cx="{cx}" cy="{h * 0.68}" r="{34 * ctx.s}" fill="{pal["accent"]}" opacity="0.9"/>'
                   + icon("sparkle", cx - 17 * ctx.s, h * 0.68 - 17 * ctx.s, 34 * ctx.s, pal["bg1"]),
            name="Brand mark", kind="shape", origin=(cx, h * 0.68))
    tracks = [anim.scale_in("title", 0, 0.8, 0.8), anim.fade_in("title", 0, 0.6),
              anim.fade_in("subtitle", 0.4, 0.6), anim.scale_in("mark", 0.7, 0.6, 0.2)]
    sb.meta["template"] = "outro"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.8}), "tracks": tracks}


@template("character_story")
def t_character_story(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "particles")
    w, h = ctx.width, ctx.height
    _scene_bg_landscape(ctx, sb, horizon=h * 0.74)
    chars = ctx.chars(1)
    spec = chars[0] if chars else {}
    scale = (h * 0.5) / 400
    cx = w * 0.5
    cy = h * 0.94
    char_svg = character(
        x=cx, y=cy, scale=scale, pose=spec.get("pose", "standing"),
        expression=spec.get("expression", "happy"),
        colors=spec.get("colors") or {}, hair_style=(spec.get("appearance") or {}).get("hair_style", "short"),
        id_prefix="hero",
    )
    sb.add("hero", char_svg, name=spec.get("name") or "Character", kind="character", origin=(cx, cy - 200 * scale))
    tracks = [anim.idle_bob("hero", ctx.duration, 8 * ctx.s), anim.fade_in("hero", 0.2, 0.8), anim.slide_in("hero", 0.2, 0.9, "up", 40)]
    speech = ctx.data.get("speech") or ctx.text("on_screen_text")
    if speech:
        bubble_w = min(w * 0.6, 720 * ctx.s)
        by = h * 0.2
        lines = wrap_text(speech, int(bubble_w / (26 * ctx.s * 0.52)))
        bh = max(110 * ctx.s, len(lines) * 36 * ctx.s + 60 * ctx.s)
        sb.add("speech", speech_bubble(w / 2 - bubble_w / 2, by, bubble_w, bh, "bottom", pal["card"],
                                       text_block(speech, w / 2, by + 48 * ctx.s, 26 * ctx.s, fill=pal["card_ink"], anchor="middle", max_chars=int(bubble_w / (26 * ctx.s * 0.52))), "speech-bubble"), name="Speech", kind="group")
        tracks += [anim.scale_in("speech", 0.8, 0.5, 0.7), anim.fade_in("speech", 0.8, 0.4)]
    narration = ctx.scene.get("narration") or ""
    if narration and not speech:
        sb.add("narration", f'<rect x="{w * 0.1}" y="{h * 0.76}" width="{w * 0.8}" height="{h * 0.16}" rx="{24 * ctx.s}" fill="{pal["bg1"]}" opacity="0.72"/>'
                             + text_block(narration, w * 0.12, h * 0.82, 28 * ctx.s, fill=pal["ink"], max_chars=int(w * 0.76 / (28 * ctx.s * 0.52))), name="Narration", kind="text")
        tracks += [anim.fade_in("narration", 1.0, 0.6), anim.slide_in("narration", 1.0, 0.6, "up", 20)]
    sb.meta["template"] = "character_story"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.4}), "tracks": tracks}


@template("dialogue")
def t_dialogue(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "bokeh")
    w, h = ctx.width, ctx.height
    lines = ctx.data.get("lines") or []
    if not lines:
        lines = [{"speaker": "A", "text": ctx.scene.get("narration") or ctx.text("on_screen_text") or "Hello."}]
    chars = ctx.chars(2)
    left, right = chars[0] if chars else {}, chars[1] if len(chars) > 1 else (chars[0] if chars else {})
    tracks = []
    char_scale = (h * 0.34) / 400
    for side, spec, x in (("left", left, w * 0.18), ("right", right, w * 0.82)):
        svg = character(x=x, y=h * 1.02, scale=char_scale, pose="talking" if side == "left" else "standing",
                        expression="happy", colors=spec.get("colors") or {}, hair_style=(spec.get("appearance") or {}).get("hair_style", "short"),
                        id_prefix=f"char-{side}")
        sb.add(f"char-{side}", svg, name=spec.get("name") or side.title(), kind="character", origin=(x, h * 0.85))
        tracks += [anim.fade_in(f"char-{side}", 0.1, 0.7), anim.idle_bob(f"char-{side}", ctx.duration, 5 * ctx.s)]
    per = max(1.4, (ctx.duration - 0.5) / max(1, len(lines)))
    for i, line in enumerate(lines[:6]):
        speaker = str(line.get("speaker", ""))
        text = str(line.get("text", ""))
        is_left = i % 2 == 0
        bw = min(w * 0.62, 640 * ctx.s)
        bx = w * 0.1 if is_left else w * 0.9 - bw
        by = h * 0.14 + i * per * 0.9
        fill = pal["card"] if is_left else pal["accent"]
        ink = pal["card_ink"] if is_left else pal["bg1"]
        sb.add(f"line-{i}", speech_bubble(bx, by, bw, 92 * ctx.s, "left" if is_left else "right", fill,
                                          text_block(text, bx + 26 * ctx.s, by + 40 * ctx.s, 24 * ctx.s, fill=ink, max_chars=int((bw - 52 * ctx.s) / (24 * ctx.s * 0.52)))
                                          + (text_block(f"{speaker}", bx + 26 * ctx.s, by + 74 * ctx.s, 16 * ctx.s, fill=ink, opacity=0.7) if speaker else ""),
                                          f"bubble-{i}"), name=f"Line {i + 1}", kind="group", origin=(bx + bw / 2, by + 46 * ctx.s))
        tracks += [anim.fade_in(f"line-{i}", 0.4 + i * per, 0.4), anim.slide_in(f"line-{i}", 0.4 + i * per, 0.5, "left" if is_left else "right", 40)]
    sb.meta["template"] = "dialogue"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.4}), "tracks": tracks}


@template("chat")
def t_chat(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "particles")
    w, h = ctx.width, ctx.height
    messages = ctx.data.get("messages") or [
        {"from": "them", "text": ctx.scene.get("narration") or "Hey you"},
        {"from": "me", "text": "Hey! Long time."},
    ]
    pw, ph = min(w * 0.52, 520 * ctx.s), h * 0.78
    px, py = (w - pw) / 2, (h - ph) / 2
    sb.add("phone", phone_frame(px, py, pw, ph, pal), name="Phone", kind="group", origin=(px + pw / 2, py + ph / 2))
    tracks = [anim.scale_in("phone", 0, 0.7, 0.85), anim.fade_in("phone", 0, 0.5)]
    for i, msg in enumerate(messages[:7]):
        if not isinstance(msg, dict):
            msg = {"from": "them", "text": str(msg)}
        mine = msg.get("from") in ("me", "user", "self")
        bw = pw * 0.66
        bx = px + pw - bw - 24 if mine else px + 24
        by = py + 90 * ctx.s + i * 78 * ctx.s
        fill = pal["accent"] if mine else pal["card"]
        ink = pal["bg1"] if mine else pal["card_ink"]
        sb.add(f"msg-{i}", f'<rect x="{bx}" y="{by}" width="{bw}" height="{62 * ctx.s}" rx="{20 * ctx.s}" fill="{fill}"/>'
                            + text_block(msg.get("text", ""), bx + 18 * ctx.s, by + 38 * ctx.s, 21 * ctx.s, fill=ink, max_chars=int((bw - 36 * ctx.s) / (21 * ctx.s * 0.52))),
                name=f"Message {i + 1}", kind="group", origin=(bx + bw / 2, by + 31 * ctx.s))
        tracks += [anim.slide_in(f"msg-{i}", 0.6 + i * 0.35, 0.45, "left" if mine else "right", 30), anim.fade_in(f"msg-{i}", 0.6 + i * 0.35, 0.35)]
    sb.meta["template"] = "chat"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("cinematic")
def t_cinematic(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "stars")
    w, h = ctx.width, ctx.height
    _scene_bg_landscape(ctx, sb, horizon=h * 0.7)
    sb.add("city", skyline(w * 0.45, h * 0.72, w * 0.6, pal["bg1"], seed=11), name="City", kind="shape")
    sb.add("car", car(w * 0.3, h * 0.86, ctx.s * 0.9, pal["accent"], pal["accent2"]), name="Car", kind="shape")
    title = ctx.text("on_screen_text") or ctx.text("title") or ""
    if title:
        sb.add("title", text_block(title, w * 0.08, h * 0.22, _fit(title, 72 * ctx.s, w * 0.6, 0.55, 32), fill=pal["ink"], weight=700, family="display", max_chars=30), name="Title", kind="text")
        tracks = [anim.fade_in("title", 1.0, 0.8), anim.slide_in("title", 1.0, 0.8, "up", 30)]
    else:
        tracks = []
    tracks += [anim.slide_in("mountains-near", 0, ctx.duration, "left", 20), anim.fade_in("car", 0.8, 0.6)]
    sb.meta["template"] = "cinematic"
    return {"document": sb.build(ctx.duration, {"type": "fade", "duration": 0.8}), "tracks": tracks}


@template("memory")
def t_memory(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "bokeh")
    w, h = ctx.width, ctx.height
    items = ctx.data.get("memories") or [{"caption": ctx.text("on_screen_text") or ctx.scene.get("title") or "A memory", "date": ""}]
    tracks = []
    cols = 1 if ctx.portrait else min(3, len(items))
    card_w = (w * 0.84) / cols
    for i, item in enumerate(items[:3]):
        caption = item.get("caption", "") if isinstance(item, dict) else str(item)
        date = item.get("date", "") if isinstance(item, dict) else ""
        col = i % cols
        cx = w * 0.08 + col * card_w + card_w / 2
        cy = h * 0.42 if not ctx.portrait else h * 0.3 + i * h * 0.22
        cw, ch = card_w * 0.86, card_w * 0.98
        tilt = (-4, 3, -2)[i % 3]
        photo_h = ch * 0.68
        sb.add(f"polaroid-{i}", f'<g transform="rotate({tilt} {cx} {cy})">'
                                f'<rect x="{cx - cw/2}" y="{cy - ch/2}" width="{cw}" height="{ch}" rx="{8 * ctx.s}" fill="#f6f0e4"/>'
                                f'<rect x="{cx - cw/2 + 14 * ctx.s}" y="{cy - ch/2 + 14 * ctx.s}" width="{cw - 28 * ctx.s}" height="{photo_h}" fill="{pal["bg2"]}"/>'
                                f'<circle cx="{cx}" cy="{cy - ch/2 + photo_h * 0.55:.0f}" r="{cw * 0.14}" fill="{pal["accent"]}" opacity="0.75"/>'
                                + mountain(cx - cw * 0.4, cy - ch / 2 + photo_h + 10, cw * 0.9, photo_h * 0.4, pal["bg1"], 0.9)
                                + text_block(caption, cx, cy + ch * 0.3, 22 * ctx.s, fill="#3b2f26", anchor="middle", family="display", max_chars=int((cw - 40) / (22 * ctx.s * 0.5)))
                                + (text_block(date, cx, cy + ch * 0.4, 16 * ctx.s, fill="#8a7a68", anchor="middle") if date else "")
                                + "</g>", name=f"Memory {i + 1}", kind="group", origin=(cx, cy))
        tracks += [anim.scale_in(f"polaroid-{i}", 0.2 + i * 0.35, 0.7, 0.5), anim.fade_in(f"polaroid-{i}", 0.2 + i * 0.35, 0.5)]
    sb.meta["template"] = "memory"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("location")
def t_location(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "grid")
    w, h = ctx.width, ctx.height
    name = ctx.data.get("place") or ctx.text("on_screen_text") or ctx.text("title") or "Somewhere wonderful"
    sub = ctx.data.get("subtitle") or ""
    cx, cy = w / 2, h * 0.48
    sb.add("pin", f'<ellipse cx="{cx}" cy="{cy + 120 * ctx.s}" rx="{60 * ctx.s}" ry="{14 * ctx.s}" fill="#000" opacity="0.25"/>'
                  + f'<path d="M{cx} {cy + 90 * ctx.s} C {cx - 74 * ctx.s} {cy + 10 * ctx.s} {cx - 56 * ctx.s} {cy - 76 * ctx.s} {cx} {cy - 76 * ctx.s} C {cx + 56 * ctx.s} {cy - 76 * ctx.s} {cx + 74 * ctx.s} {cy + 10 * ctx.s} {cx} {cy + 90 * ctx.s} Z" fill="{pal["accent"]}"/>'
                  + f'<circle cx="{cx}" cy="{cy - 10 * ctx.s}" r="{24 * ctx.s}" fill="{pal["bg1"]}"/>',
            name="Pin", kind="shape", origin=(cx, cy + 90 * ctx.s))
    rings = "".join(f'<circle cx="{cx}" cy="{cy + 90 * ctx.s}" r="{(80 + i * 60) * ctx.s}" fill="none" stroke="{pal["accent2"]}" stroke-opacity="{0.3 - i * 0.08}" stroke-width="2"/>' for i in range(3))
    sb.add("rings", rings, name="Rings", kind="shape")
    sb.add("place", text_block(name, cx, h * 0.72, _fit(name, 64 * ctx.s, w * 0.8, 0.55, 30), fill=pal["ink"], anchor="middle", weight=700, family="display", max_chars=40), name="Place", kind="text")
    if sub:
        sb.add("subtitle", text_block(sub, cx, h * 0.78, 26 * ctx.s, fill=pal["muted"], anchor="middle"), name="Subtitle", kind="text")
    tracks = [anim.slide_in("pin", 0, 0.8, "down", 80), anim.fade_in("pin", 0, 0.5), anim.fade_in("rings", 0.4, 0.8),
              anim.fade_in("place", 0.6, 0.6), anim.fade_in("subtitle", 0.8, 0.6)]
    sb.meta["template"] = "location"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("product")
def t_product(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "particles")
    w, h = ctx.width, ctx.height
    name = ctx.text("title") or ctx.text("on_screen_text") or "The Product"
    tagline = ctx.data.get("tagline") or ctx.scene.get("narration") or ""
    price = ctx.data.get("price") or ""
    cx, cy = w / 2, h * 0.44
    card_w, card_h = min(w * 0.66, 900 * ctx.s), h * 0.5
    sb.add("card", f'<rect x="{cx - card_w/2}" y="{cy - card_h/2}" width="{card_w}" height="{card_h}" rx="{32 * ctx.s}" fill="{pal["card"]}" opacity="0.85" stroke="{pal["accent"]}" stroke-opacity="0.25"/>',
           name="Card", kind="shape", origin=(cx, cy))
    sb.add("orb", f'<circle cx="{cx}" cy="{cy - card_h * 0.12}" r="{card_h * 0.2}" fill="{pal["accent"]}" opacity="0.2"/>'
                  + f'<circle cx="{cx}" cy="{cy - card_h * 0.12}" r="{card_h * 0.13}" fill="{pal["accent2"]}" opacity="0.85"/>', name="Orb", kind="shape", origin=(cx, cy - card_h * 0.12))
    sb.add("name", text_block(name, cx, cy + card_h * 0.24, _fit(name, 56 * ctx.s, card_w * 0.8, 0.55, 28), fill=pal["ink"], weight=700, anchor="middle", family="display", max_chars=26), name="Name", kind="text")
    if tagline:
        sb.add("tagline", text_block(tagline, cx, cy + card_h * 0.34, 24 * ctx.s, fill=pal["muted"], anchor="middle", max_chars=int(card_w * 0.84 / (24 * ctx.s * 0.52))), name="Tagline", kind="text")
    if price:
        sb.add("price", f'<rect x="{cx - 80 * ctx.s}" y="{cy + card_h * 0.42}" width="{160 * ctx.s}" height="{52 * ctx.s}" rx="{26 * ctx.s}" fill="{pal["accent"]}"/>'
                        + text_block(price, cx, cy + card_h * 0.42 + 34 * ctx.s, 24 * ctx.s, fill=pal["bg1"], weight=700, anchor="middle"), name="Price", kind="shape")
    tracks = [anim.scale_in("card", 0, 0.7, 0.85), anim.fade_in("card", 0, 0.5), anim.scale_in("orb", 0.3, 0.8, 0.1),
              anim.fade_in("name", 0.5, 0.6), anim.slide_in("name", 0.5, 0.6), anim.fade_in("tagline", 0.7, 0.6)]
    if price:
        tracks.append(anim.scale_in("price", 0.9, 0.5, 0.4))
    sb.meta["template"] = "product"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


@template("data_viz")
def t_data_viz(ctx: SceneContext) -> dict:
    pal = _palette(ctx)
    sb = SceneBuilder(ctx.width, ctx.height, pal, ctx.style)
    _bg(ctx, sb, "grid")
    w, h = ctx.width, ctx.height
    value = str(ctx.data.get("value") or ctx.data.get("number") or "68%")
    label = ctx.data.get("label") or ctx.text("title") or "The headline"
    caption = ctx.data.get("caption") or ctx.scene.get("narration") or ""
    cx, cy = w / 2, h * 0.44
    r = min(w, h) * 0.18
    circ = 6.2832 * r
    frac = 0.68
    import re

    m = re.search(r"(\d+(?:\.\d+)?)", value)
    if m:
        num = float(m.group(1))
        frac = min(1.0, num / 100) if num <= 100 else 0.8
    sb.add("ring-bg", f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{pal["card"]}" stroke-width="{26 * ctx.s}"/>', name="Ring background", kind="shape")
    sb.add("ring", f'<circle id="ring-arc" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{pal["accent"]}" stroke-width="{26 * ctx.s}" stroke-linecap="round" stroke-dasharray="{circ * frac:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>', name="Ring", kind="shape", origin=(cx, cy))
    sb.add("value", text_block(value, cx, cy + 22 * ctx.s, _fit(value, 96 * ctx.s, r * 1.3, 0.55, 40), fill=pal["ink"], weight=700, anchor="middle"), name="Value", kind="text")
    sb.add("label", text_block(label, cx, cy + r + 78 * ctx.s, 40 * ctx.s, fill=pal["ink"], weight=600, anchor="middle", max_chars=44), name="Label", kind="text")
    if caption:
        sb.add("caption", text_block(caption, cx, cy + r + 120 * ctx.s, 22 * ctx.s, fill=pal["muted"], anchor="middle", max_chars=70), name="Caption", kind="text")
    tracks = [anim.fade_in("ring-bg", 0, 0.5), anim.draw_on("ring", 0.2, 1.2), anim.scale_in("value", 0.5, 0.6, 0.7), anim.fade_in("value", 0.5, 0.5),
              anim.fade_in("label", 0.9, 0.6), anim.fade_in("caption", 1.1, 0.6)]
    sb.meta["template"] = "data_viz"
    return {"document": sb.build(ctx.duration), "tracks": tracks}


def render_scene(ctx: SceneContext) -> dict:
    fn = TEMPLATES.get(ctx.scene.get("type", "text_card"), t_text_card)
    result = fn(ctx)
    doc = result["document"]
    doc["meta"]["template"] = ctx.scene.get("type", "text_card")
    tracks = result.get("tracks") or []
    doc["animation"] = {"tracks": tracks}
    return doc
