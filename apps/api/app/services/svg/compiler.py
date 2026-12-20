"""Compile scene documents to SVG, at rest or at a given frame time."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from app.services.svg.animation import tracks_at

SHAPE_TAGS = {"path", "line", "circle", "ellipse", "rect", "polyline", "polygon"}


def _num(v: float) -> str:
    s = f"{float(v):.2f}"
    return s.rstrip("0").rstrip(".")


def _wrapper_transform(props: dict, origin: list | tuple) -> str:
    parts = []
    if "translate" in props:
        dx, dy = props["translate"]
        parts.append(f"translate({_num(dx)} {_num(dy)})")
    if "rotate" in props:
        parts.append(f"rotate({_num(props['rotate'])} {_num(origin[0])} {_num(origin[1])})")
    if "scale" in props:
        s = _num(props["scale"])
        ox, oy = origin
        parts.append(f"translate({_num(ox)} {_num(oy)}) scale({s}) translate({_num(-ox)} {_num(-oy)})")
    return " ".join(parts)


def _apply_props(el: ET.Element, props: dict) -> None:
    if "opacity" in props:
        base = float(el.get("opacity", 1) or 1)
        el.set("opacity", _num(base * float(props["opacity"])))
    if "fill" in props and isinstance(props["fill"], str):
        el.set("fill", props["fill"])
    if "translate" in props:
        dx, dy = props["translate"]
        el.set("transform", f"translate({_num(dx)} {_num(dy)}) " + (el.get("transform") or ""))
    if "scale" in props:
        el.set("transform", f"scale({_num(props['scale'])}) " + (el.get("transform") or ""))
    if "rotate" in props:
        el.set("transform", f"rotate({_num(props['rotate'])}) " + (el.get("transform") or ""))
    if "draw" in props:
        el.set("pathLength", "1")
        el.set("stroke-dasharray", "1")
        el.set("stroke-dashoffset", _num(1 - float(props["draw"])))


def _apply_markup_animation(markup: str, state: dict[str, dict], draw_progress: float | None = None) -> str:
    if not state and draw_progress is None:
        return markup
    needs_parse = draw_progress is not None or any(f'id="{tid}"' in markup for tid in state)
    if not needs_parse:
        return markup
    try:
        root = ET.fromstring(f"<root>{markup}</root>")
    except ET.ParseError:
        return markup
    changed = False
    draw_done = draw_progress is None
    for el in root.iter():
        eid = el.get("id")
        if eid and eid in state:
            _apply_props(el, state[eid])
            changed = True
        if not draw_done and el.tag in SHAPE_TAGS and el.get("stroke") not in (None, "none"):
            el.set("pathLength", "1")
            el.set("stroke-dasharray", "1")
            el.set("stroke-dashoffset", _num(1 - float(draw_progress)))
            draw_done = True
            changed = True
    if not changed:
        return markup
    return "".join(ET.tostring(child, encoding="unicode") for child in root)


def compile_scene_svg(document: dict, tracks: list[dict] | None = None, t: float | None = None) -> str:
    """Render one scene document to an SVG string.

    When t is given, animation tracks are evaluated at that time in seconds.
    """
    width = int(document.get("width") or 1920)
    height = int(document.get("height") or 1080)
    layers = document.get("layers") or []
    meta = document.get("meta") or {}
    defs = meta.get("defs") or ""
    state = tracks_at(tracks or [], t) if t is not None else {}
    layer_ids = {layer.get("id") for layer in layers}

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" data-scene="{document.get("meta", {}).get("template", "scene")}">'
    ]
    if defs:
        parts.append(f"<defs>{defs}</defs>")
    for layer in layers:
        if layer.get("hidden"):
            continue
        lid = layer.get("id", "")
        props = dict(state.get(lid, {}))
        opacity = float(layer.get("opacity", 1) or 1) * float(props.pop("opacity", 1))
        draw = props.pop("draw", None)
        transform = _wrapper_transform(props, layer.get("origin") or [width / 2, height / 2])
        inner_state = {k: v for k, v in state.items() if k not in layer_ids}
        inner = _apply_markup_animation(layer.get("svg", ""), inner_state, draw)
        attrs = f'id="{lid}" data-layer="{lid}" opacity="{_num(opacity)}"'
        if transform:
            attrs += f' transform="{transform}"'
        parts.append(f"<g {attrs}>{inner}</g>")
    parts.append("</svg>")
    return "".join(parts)


def compile_still(document: dict) -> str:
    """The fully visible frame of a scene (all animations at their end state)."""
    tracks = (document.get("animation") or {}).get("tracks") or []
    end = max((kf["t"] for tr in tracks for kf in tr.get("keyframes", [])), default=0)
    return compile_scene_svg(document, tracks, end)
