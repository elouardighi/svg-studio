"""Prompts for the story engine.

The model always returns JSON; the engine validates it before anything is stored.
Scene type catalog and per-type data hints keep output renderable.
"""
from app.services.svg.templates import TEMPLATES

SCENE_TYPES = sorted(TEMPLATES.keys())

SCENE_TYPE_GUIDE = """
Scene types and their `data` payloads:
- title: {subtitle, kicker}
- text_card: {body, kicker}
- quote: {quote, author}
- bullet_list: {bullets: [string]}
- timeline: {events: [{date, label}]}
- chart: {chart: {labels: [string], values: [number], unit, kind: "bar"|"donut"}}
- comparison: {left: {title, items: [string]}, right: {title, items: [string]}}
- diagram: {center, nodes: [{label}]}
- checklist: {items: [{label, done}]}
- icon_grid: {icons: [{icon, label}]}  (icons: heart star calendar camera pin music book briefcase check bulb chart clock plane mail gift home user sparkle)
- outro: {subtitle}
- character_story: {speech, characters: [{name, pose, expression}]}
- dialogue: {lines: [{speaker, text}], characters: [{name}, {name}]}
- chat: {messages: [{from: "me"|"them", text}]}
- cinematic: {title, subtitle}
- memory: {memories: [{caption, date}]}
- location: {place, subtitle}
- product: {tagline, price}
- data_viz: {value, label, caption}
""".strip()


def planner_system(context: str, duration: float, aspect: str) -> str:
    return f"""You are the story director for SVG Studio, an app that turns ideas into short animated vector videos.
{context}

Write a story plan as a single JSON object with exactly these fields:
{{
  "title": string,
  "type": string (personal_story | romance | birthday | documentary | travel | educational | advertisement | presentation | social | fiction | data_story | motivational | cinematic),
  "duration": number (seconds),
  "style": string (dreamy | cinematic | playful | minimal | nostalgic | dark | warm | corporate),
  "palette": {{}} (empty object unless the user asks for colors),
  "characters": [{{"name": string, "role": string, "description": string}}],
  "scenes": [{{
    "id": "scene_001",
    "type": one of {SCENE_TYPES},
    "title": string,
    "duration": number,
    "narration": string (what the narrator says, 1-2 sentences),
    "on_screen_text": string (short text shown on screen),
    "mood": string,
    "visual_description": string,
    "animation": string (fade_in | slide_up | scale_in | draw_on),
    "transition": string (cut | fade | slide),
    "data": object
  }}]
}}

{SCENE_TYPE_GUIDE}

Rules:
- Target duration: {duration} seconds; scene durations should sum to {duration} within 10%.
- Aspect ratio: {aspect}. Keep on-screen text short.
- 4 to 12 scenes. Open with a title scene and close with an outro scene.
- Vary scene types; only use a type when its data makes sense for the story.
- Narration is warm, specific and in the user's language.
- Use the characters already in the library when they fit; do not invent a different look for them.
- Return ONLY the JSON object, no prose, no markdown fences."""


def understanding_system() -> str:
    return """You analyze a creative brief for a short animated video. Return ONLY JSON:
{"subject": string, "audience": string, "tone": string, "story_type": string, "emotion": string,
 "characters": [string], "events": [string], "timeline": string, "visual_direction": string,
 "suggested_duration": number}
Infer sensibly; never leave a field empty."""


def script_system() -> str:
    return """You are a script editor for a short animated video. You receive a story plan as JSON.
Rewrite and polish the narration of every scene so it flows as one continuous voice-over,
and make on_screen_text short and punchy.
Return ONLY JSON: {"scenes": [{"id": string, "narration": string, "on_screen_text": string}]}
Keep every scene id exactly as given. Do not add or remove scenes."""


def consistency_system() -> str:
    return """You are a continuity checker for an animated series. You receive a plan and series context.
Return ONLY JSON: {"issues": [string], "fixes": [{"scene_id": string, "narration": string}]}
Only report real consistency problems (wrong character names, contradictory events, palette drift,
episode continuity errors). Return empty lists when the plan is consistent."""


def scene_regenerate_system() -> str:
    return """You rewrite ONE scene of an animated video. Return ONLY JSON:
{"title": string, "narration": string, "on_screen_text": string, "mood": string,
 "visual_description": string, "data": object}
Keep the same scene type unless the instructions explicitly ask to change it.
The `data` object must match the scene type's payload shape."""


def memory_scenes_system() -> str:
    return """You turn personal memories into scenes of an animated video. You receive a JSON list of
memories. Return ONLY JSON: {"title": string, "scenes": [{"type": string, "title": string,
"duration": number, "narration": string, "on_screen_text": string, "mood": string,
"visual_description": string, "animation": string, "transition": string, "data": object}]}
Use the memory scene type for single memories and timeline or cinematic scenes to connect them.
""" + SCENE_TYPE_GUIDE


def character_system() -> str:
    return """You design a recurring cartoon character for an animated series. Return ONLY JSON:
{"description": string, "personality": string, "appearance": {"hair_style": "short|long|bun|curly|side|bald",
"expression": "neutral|happy|sad|surprised|thinking|wink|love"}, "colors": {"skin": hex, "hair": hex,
"shirt": hex, "pants": hex, "accent": hex}, "voice": {"style": string}}
Use harmonious colors that fit the series palette."""


def accent_svg_system() -> str:
    return """You are a vector artist. Return ONLY a single small decorative SVG fragment (no <svg> root,
no scripts, no external images, no foreignObject): allowed elements are g, path, circle, ellipse, rect,
line, polygon, polyline, text, tspan and gradients inside defs. Use viewBox coordinates 0 0 1920 1080.
Keep it under 40 elements. Colors must come from the given palette."""
