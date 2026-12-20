import xml.etree.ElementTree as ET

import pytest

from app.core.svg_sanitize import sanitize_svg, sanitize_svg_fragment
from app.services.svg import animation as anim
from app.services.svg.compiler import compile_scene_svg
from app.services.svg.templates import TEMPLATES, SceneContext, render_scene
from app.services.svg.tokens import palette_for


def _ctx(scene_type: str, **overrides) -> SceneContext:
    scene = {
        "id": "scene_001", "type": scene_type, "title": "A Title", "duration": 6,
        "narration": "This is a narration line. It has two sentences.",
        "on_screen_text": "Hello world", "mood": "hope", "visual_description": "test",
        "data": {}, **overrides,
    }
    return SceneContext(scene=scene, palette=palette_for("dreamy"), width=1920, height=1080, duration=6)


@pytest.mark.parametrize("scene_type", sorted(TEMPLATES.keys()))
def test_every_template_compiles_to_valid_svg(scene_type):
    ctx = _ctx(scene_type)
    doc = render_scene(ctx)
    assert doc["layers"], f"{scene_type} produced no layers"
    svg = compile_scene_svg(doc, doc["animation"]["tracks"], 2.0)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert root.get("width") == "1920"


@pytest.mark.parametrize("scene_type", ["title", "chart", "timeline", "character_story", "chat", "dialogue"])
def test_templates_multi_aspect(scene_type):
    for w, h in ((1080, 1920), (1080, 1080)):
        ctx = SceneContext(scene=_ctx(scene_type).scene, palette=palette_for("nostalgic"), width=w, height=h, duration=5)
        doc = render_scene(ctx)
        svg = compile_scene_svg(doc, doc["animation"]["tracks"], 1.0)
        ET.fromstring(svg)


def test_animation_easing_and_interpolation():
    assert anim.ease("linear", 0.5) == pytest.approx(0.5)
    assert anim.ease("easeIn", 0.5) == pytest.approx(0.25)
    tr = anim.track("x", "opacity", [anim.kf(0, 0, "linear"), anim.kf(2, 1, "linear")])
    assert anim.evaluate_track(tr, 1.0) == pytest.approx(0.5)
    translate = anim.track("x", "translate", [anim.kf(0, [0, 100]), anim.kf(1, [0, 0])])
    assert anim.evaluate_track(translate, 1.0) == [0, 0]
    color = anim.track("x", "fill", [anim.kf(0, "#000000", "linear"), anim.kf(1, "#ffffff", "linear")])
    assert anim.evaluate_track(color, 0.5) == "#7f7f7f"


def test_sanitizer_strips_scripts_and_handlers():
    dirty = '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><rect width="10" height="10" onload="alert(2)" fill="red"/><a href="https://evil.example"><text>hi</text></a></svg>'
    clean = sanitize_svg(dirty)
    assert "script" not in clean
    assert "onload" not in clean
    assert "evil.example" not in clean
    ET.fromstring(clean)


def test_sanitizer_blocks_external_urls_in_fill():
    dirty = '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(https://evil.example/x.svg#a)" width="10" height="10"/></svg>'
    clean = sanitize_svg(dirty)
    assert "evil.example" not in clean


def test_fragment_sanitize_keeps_shapes():
    frag = sanitize_svg_fragment('<circle cx="10" cy="10" r="5" fill="#fff"/><script>x</script>')
    assert "<circle" in frag and "script" not in frag


def test_compiler_layer_transform_is_applied():
    doc = {
        "width": 100, "height": 100, "background": {}, "meta": {},
        "layers": [{"id": "a", "name": "A", "type": "shape", "svg": '<rect width="10" height="10" fill="red"/>',
                    "opacity": 1, "origin": [50, 50], "hidden": False}],
    }
    tracks = [anim.track("a", "translate", [anim.kf(0, [10, 20]), anim.kf(1, [30, 40])])]
    svg = compile_scene_svg(doc, tracks, 1.0)
    assert "translate(30 40)" in svg
    tracks_op = [anim.track("a", "opacity", [anim.kf(0, 0), anim.kf(1, 0.5)])]
    svg2 = compile_scene_svg(doc, tracks_op, 1.0)
    assert 'opacity="0.5"' in svg2
