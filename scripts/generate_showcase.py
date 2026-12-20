"""Generate the SVG Studio showcase art.

Renders every scene template through the real SVG engine, composes a gallery and a
poster, and rasterizes both with the same resvg helper the video renderer uses.

Run from the repo root:
    apps/api/.venv/Scripts/python scripts/generate_showcase.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.services.characters.generator import derive_appearance, derive_colors  # noqa: E402
from app.services.render.rasterizer import Rasterizer  # noqa: E402
from app.services.svg.components import EXPRESSIONS, POSES, character  # noqa: E402
from app.services.svg.compiler import compile_scene_svg  # noqa: E402
from app.services.svg.templates import TEMPLATES, SceneContext, render_scene  # noqa: E402
from app.services.svg.tokens import palette_for  # noqa: E402

OUT = ROOT / "docs" / "showcase"
OUT.mkdir(parents=True, exist_ok=True)
PALETTE = palette_for("dreamy")

MAYA = {
    "name": "Maya",
    "appearance": {**derive_appearance("Maya"), "hair_style": "long"},
    "colors": derive_colors("Maya", PALETTE),
}
SAM = {
    "name": "Sam",
    "appearance": {**derive_appearance("Sam"), "hair_style": "short"},
    "colors": derive_colors("Sam", {**PALETTE, "accent": "#4fe3d0"}),
}

SAMPLES: dict[str, dict] = {
    "title": {"title": "The Little Moments", "on_screen_text": "The Little Moments",
              "data": {"subtitle": "A story about us", "kicker": "SVG STUDIO PRESENTS"}, "mood": "love"},
    "text_card": {"title": "It started with coffee", "data": {"kicker": "CHAPTER ONE", "body": "A rainy Tuesday in Lisbon, two strangers sharing the last table by the window."}, "mood": "nostalgia"},
    "quote": {"data": {"quote": "Some moments are small, and they stay forever.", "author": "Maya"}, "mood": "hope"},
    "bullet_list": {"title": "What mattered", "data": {"bullets": ["The first walk home", "Burning the pasta", "Midnight talks", "Every single Sunday"]}, "mood": "hope"},
    "timeline": {"title": "The journey", "data": {"events": [{"date": "2019", "label": "We met"}, {"date": "2020", "label": "First trip"}, {"date": "2021", "label": "Moved in"}, {"date": "2023", "label": "The little one"}]}, "mood": "nostalgia"},
    "chart": {"title": "By the numbers", "data": {"chart": {"labels": ["Trips", "Photos", "Songs", "Sundays"], "values": [12, 86, 240, 52], "unit": "", "kind": "bar"}}, "mood": "calm"},
    "comparison": {"title": "Then and now", "data": {"left": {"title": "Before", "items": ["One tiny apartment", "Two empty calendars"]}, "right": {"title": "After", "items": ["A home full of plants", "Every weekend planned"]}}, "mood": "happy"},
    "diagram": {"title": "How it fits together", "data": {"center": "Us", "nodes": [{"label": "Adventure"}, {"label": "Patience"}, {"label": "Laughter"}, {"label": "Home"}]}, "mood": "calm"},
    "checklist": {"title": "Our bucket list", "data": {"items": [{"label": "See the northern lights", "done": True}, {"label": "Learn to make ramen", "done": True}, {"label": "Drive the coast road", "done": False}, {"label": "Build a garden", "done": False}]}, "mood": "hope"},
    "icon_grid": {"title": "Inside this story", "data": {"icons": [{"icon": "heart", "label": "Love"}, {"icon": "pin", "label": "Places"}, {"icon": "camera", "label": "Moments"}, {"icon": "music", "label": "Music"}]}, "mood": "love"},
    "outro": {"on_screen_text": "Thank you for watching", "data": {"subtitle": "Made with SVG Studio"}, "mood": "hope"},
    "character_story": {"title": "Us", "data": {"speech": "Every story starts with one small moment."}, "mood": "love"},
    "dialogue": {"data": {"lines": [{"speaker": "Maya", "text": "Do you remember the first song?"}, {"speaker": "Sam", "text": "Every word of it."}]}, "mood": "love"},
    "chat": {"data": {"messages": [{"from": "them", "text": "Landing in 20 minutes"}, {"from": "me", "text": "I'll be by the coffee shop"}, {"from": "them", "text": "The one where it started?"}, {"from": "me", "text": "The very same."}]}, "mood": "happy"},
    "cinematic": {"on_screen_text": "Our Story", "mood": "cinematic"},
    "memory": {"data": {"memories": [{"caption": "Lisbon, 2019", "date": "the beginning"}, {"caption": "The coast", "date": "first summer"}, {"caption": "Home", "date": "now"}]}, "mood": "nostalgia"},
    "location": {"data": {"place": "Lisbon, Portugal", "subtitle": "Where it all began"}, "mood": "nostalgia"},
    "product": {"title": "SVG Studio", "data": {"tagline": "Describe it. Watch it move.", "price": "Free"}, "mood": "hope"},
    "data_viz": {"data": {"value": "86%", "label": "Of our photos are of you", "caption": "A very scientific study"}, "mood": "love"},
}


def build_character_sheet() -> str:
    w, h = 1920, 1080
    colors = MAYA["colors"]
    hair = MAYA["appearance"]["hair_style"]
    cell_w, cell_h = 200, 380
    pose_y, expr_y = 170, 620
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<defs><linearGradient id="cs-bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#0b0716"/><stop offset="0.6" stop-color="#191029"/><stop offset="1" stop-color="#0a1a24"/>'
        '</linearGradient><linearGradient id="cs-title" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>',
        f'<rect width="{w}" height="{h}" fill="url(#cs-bg)"/>',
        '<rect x="0" y="0" width="6" height="150" fill="url(#cs-title)"/>',
        '<text x="72" y="82" font-family="Segoe UI, Arial, sans-serif" font-size="42" font-weight="700" fill="#f2effa">Character studio</text>',
        '<text x="72" y="116" font-family="Segoe UI, Arial, sans-serif" font-size="18" fill="#9691ab">One definition, nine poses and seven expressions - generated as pure SVG, reused across episodes.</text>',
        '<text x="72" y="160" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#6f6a82" letter-spacing="3">POSES</text>',
        '<text x="72" y="610" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#6f6a82" letter-spacing="3">EXPRESSIONS</text>',
    ]
    for i, pose in enumerate(POSES):
        x = 72 + i * 204
        body = character(x=100, y=390, scale=1.0, pose=pose, expression="happy", colors=colors, hair_style=hair, id_prefix=f"cs-{pose}")
        parts.append(
            f'<g><rect x="{x - 20}" y="{pose_y - 30}" width="188" height="370" rx="18" fill="#ffffff" fill-opacity="0.025" stroke="#ffffff" stroke-opacity="0.07"/>'
            f'<svg x="{x}" y="{pose_y}" width="148" height="296" viewBox="0 0 200 400">{body}</svg>'
            f'<text x="{x + 54}" y="{pose_y + 344}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" fill="#9691ab">{pose}</text></g>'
        )
    for i, expression in enumerate(EXPRESSIONS):
        x = 72 + i * 262
        body = character(x=100, y=390, scale=1.0, pose="standing", expression=expression, colors=colors, hair_style=hair, id_prefix=f"cs-ex-{expression}")
        parts.append(
            f'<g><rect x="{x - 20}" y="{expr_y - 30}" width="242" height="370" rx="18" fill="#ffffff" fill-opacity="0.025" stroke="#ffffff" stroke-opacity="0.07"/>'
            f'<svg x="{x + 26}" y="{expr_y}" width="148" height="296" viewBox="0 0 200 400">{body}</svg>'
            f'<text x="{x + 100}" y="{expr_y + 344}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" fill="#9691ab">{expression}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _namespace_ids(svg: str, prefix: str) -> str:
    ids = set(re.findall(r'id="([^"]+)"', svg))
    for elem_id in sorted(ids, key=len, reverse=True):
        new = f"{prefix}-{elem_id}"
        svg = svg.replace(f'id="{elem_id}"', f'id="{new}"')
        svg = svg.replace(f"url(#{elem_id})", f"url(#{new})")
        svg = svg.replace(f'href="#{elem_id}"', f'href="#{new}"')
    return svg


def render_stills() -> dict[str, str]:
    stills: dict[str, str] = {}
    for scene_type in sorted(TEMPLATES):
        scene = {"id": f"showcase-{scene_type}", "type": scene_type, "duration": 6, **SAMPLES.get(scene_type, {})}
        ctx = SceneContext(
            scene=scene, palette=PALETTE, width=1920, height=1080, style="dreamy", duration=6,
            characters=[MAYA, SAM],
        )
        doc = render_scene(ctx)
        tracks = (doc.get("animation") or {}).get("tracks") or []
        end = max((kf["t"] for tr in tracks for kf in tr.get("keyframes", [])), default=6)
        stills[scene_type] = compile_scene_svg(doc, tracks, end)
    return stills


HEADER = 132
COLS = 4
THUMB_W, THUMB_H = 440, 248
GAP = 18
LABEL_H = 26


def build_gallery(stills: dict[str, str]) -> str:
    rows = (len(stills) + COLS - 1) // COLS
    width = COLS * THUMB_W + (COLS + 1) * GAP
    height = HEADER + rows * (THUMB_H + LABEL_H + GAP) + GAP
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><linearGradient id="g-bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#07060d"/><stop offset="0.6" stop-color="#120c22"/><stop offset="1" stop-color="#0a1520"/>'
        '</linearGradient>'
        '<linearGradient id="g-title" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>',
        f'<rect width="{width}" height="{height}" fill="url(#g-bg)"/>',
        f'<text x="{GAP}" y="72" font-family="Segoe UI, Arial, sans-serif" font-size="44" font-weight="700" fill="#f2effa">Scene library</text>',
        f'<text x="{GAP}" y="104" font-family="Segoe UI, Arial, sans-serif" font-size="18" fill="#9691ab">{len(stills)} layered SVG templates rendered by the real engine - every element editable</text>',
        '<rect x="0" y="0" width="6" height="132" fill="url(#g-title)"/>',
    ]
    for i, (scene_type, still) in enumerate(stills.items()):
        col, row = i % COLS, i // COLS
        x = GAP + col * (THUMB_W + GAP)
        y = HEADER + row * (THUMB_H + LABEL_H + GAP)
        inner = _namespace_ids(still, f"t{i}")
        inner = re.sub(r"^<svg[^>]*>", "", inner).removesuffix("</svg>")
        parts.append(
            f'<g><rect x="{x - 1}" y="{y - 1}" width="{THUMB_W + 2}" height="{THUMB_H + 2}" rx="12" fill="none" stroke="#ffffff" stroke-opacity="0.12"/>'
            f'<svg x="{x}" y="{y}" width="{THUMB_W}" height="{THUMB_H}" viewBox="0 0 1920 1080">{inner}</svg>'
            f'<text x="{x + 4}" y="{y + THUMB_H + 18}" font-family="Segoe UI, Arial, sans-serif" font-size="13" fill="#9691ab">{scene_type.replace("_", " ")}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)


def build_poster(stills: dict[str, str]) -> str:
    w, h = 1920, 1080
    picks = ["cinematic", "character_story", "timeline"]
    cards = []
    for i, key in enumerate(picks):
        inner = _namespace_ids(stills[key], f"p{i}")
        inner = re.sub(r"^<svg[^>]*>", "", inner).removesuffix("</svg>")
        x = 180 + i * 540
        cards.append(
            f'<g><rect x="{x - 2}" y="{h - 400 - 2}" width="504" height="284" rx="16" fill="#0d0b16" stroke="#ffffff" stroke-opacity="0.12"/>'
            f'<svg x="{x}" y="{h - 400}" width="500" height="280" viewBox="0 0 1920 1080">{inner}</svg></g>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0b0716"/><stop offset="0.55" stop-color="#1b1035"/><stop offset="1" stop-color="#0a1a24"/>
  </linearGradient>
  <radialGradient id="glow" cx="0.78" cy="0.22" r="0.6">
    <stop offset="0" stop-color="#a78bfa" stop-opacity="0.35"/><stop offset="1" stop-color="#a78bfa" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glow2" cx="0.12" cy="0.9" r="0.5">
    <stop offset="0" stop-color="#22d3ee" stop-opacity="0.16"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="title" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#c4b5fd"/><stop offset="1" stop-color="#67e8f9"/>
  </linearGradient>
</defs>
<rect width="{w}" height="{h}" fill="url(#bg)"/>
<rect width="{w}" height="{h}" fill="url(#glow)"/>
<rect width="{w}" height="{h}" fill="url(#glow2)"/>
<g opacity="0.5">
  {''.join(f'<circle cx="{(i * 263) % w}" cy="{(i * 149) % 620 + 40}" r="{2 if i % 3 else 3}" fill="#ffffff" opacity="{0.10 + (i % 4) * 0.05}"/>' for i in range(26))}
</g>
<rect x="180" y="212" width="120" height="6" rx="3" fill="url(#title)"/>
<text x="180" y="300" font-family="Georgia, serif" font-size="112" font-weight="700" fill="#f6f1ff">SVG Studio</text>
<text x="184" y="356" font-family="Segoe UI, Arial, sans-serif" font-size="34" fill="#c9b8e8">Describe a story. It writes, draws, animates and renders it.</text>
<g font-family="Segoe UI, Arial, sans-serif" font-size="21" fill="#e9e2ff">
  {''.join(f'<g transform="translate(180 {400 + i * 42})"><rect x="0" y="-22" width="{len(label) * 11.6 + 34}" height="34" rx="17" fill="#a78bfa" fill-opacity="0.13" stroke="#a78bfa" stroke-opacity="0.3"/><circle cx="18" cy="-5" r="4" fill="#22d3ee"/><text x="32" y="1">{label}</text></g>' for i, label in enumerate(["AI story engine", "editable SVG scenes", "local-first rendering", "MCP tools", "MP4 · WebM · GIF"]))}
</g>
<text x="180" y="640" font-family="Segoe UI, Arial, sans-serif" font-size="20" fill="#9691ab">Every frame is a layered SVG document you can edit, animate and re-render.</text>
{''.join(cards)}
<text x="180" y="{h - 56}" font-family="Segoe UI, Arial, sans-serif" font-size="20" fill="#9691ab">Next.js 15 · FastAPI · PostgreSQL/SQLite · resvg · ffmpeg</text>
<text x="{w - 180}" y="{h - 56}" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="20" fill="#9691ab">github.com/elouardighi/svg-studio</text>
</svg>'''


def main() -> None:
    stills = render_stills()
    gallery = build_gallery(stills)
    poster = build_poster(stills)
    sheet = build_character_sheet()
    (OUT / "scene-gallery.svg").write_text(gallery, encoding="utf-8")
    (OUT / "poster.svg").write_text(poster, encoding="utf-8")
    (OUT / "character-sheet.svg").write_text(sheet, encoding="utf-8")
    raster = Rasterizer()
    tmp = OUT / "_raster"
    for name, svg in (("poster", poster), ("scene-gallery", gallery), ("character-sheet", sheet)):
        png = raster.rasterize([svg], tmp / name)[0]
        target = OUT / f"{name}.png"
        target.write_bytes(png.read_bytes())
        print(f"wrote {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")
    import shutil

    shutil.rmtree(tmp, ignore_errors=True)
    print("done")


if __name__ == "__main__":
    main()
