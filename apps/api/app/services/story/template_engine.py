"""Deterministic story plans.

Used when no AI provider is configured (clearly labeled in the UI), when every
provider fails, or when a model returns an invalid plan twice. It is a real,
useful generator: it structures the user's own words into scenes without
pretending to be an LLM.
"""
from __future__ import annotations

import re

from app.services.story.prompts import SCENE_TYPES
from app.schemas.story import ScenePlan, StoryPlan

TYPE_HINTS = [
    ("romance", ("love", "relationship", "girlfriend", "boyfriend", "wedding", "anniversary", "partner", "our story")),
    ("birthday", ("birthday", "bday", "turns")),
    ("travel", ("trip", "travel", "journey", "vacation", "roadtrip", "adventure")),
    ("documentary", ("documentary", "history", "family", "grandma", "grandpa", "remember")),
    ("educational", ("explain", "learn", "teach", "lesson", "how to", "tutorial")),
    ("advertisement", ("product", "brand", "launch", "sell", "advert", "ad ", "sale")),
    ("presentation", ("pitch", "company", "report", "presentation", "business")),
    ("data_story", ("data", "chart", "numbers", "growth", "stats", "revenue")),
    ("motivational", ("dream", "motivat", "inspire", "never give up", "believe")),
]


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", str(text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def _title_from(brief: str, story_type: str) -> str:
    words = re.findall(r"[\w'À-ÿ-]+", brief)
    if words:
        candidate = " ".join(words[:6])
        return candidate[:1].upper() + candidate[1:]
    return {
        "romance": "Our Story", "birthday": "Happy Birthday", "travel": "The Journey",
        "documentary": "A Family Story", "educational": "Simply Explained",
        "advertisement": "Introducing", "presentation": "The Big Picture",
        "data_story": "By the Numbers", "motivational": "Keep Going",
    }.get(story_type, "A Short Story")


def _detect_type(brief: str) -> str:
    low = brief.lower()
    for story_type, hints in TYPE_HINTS:
        if any(h in low for h in hints):
            return story_type
    return "personal_story"


def _scene(type_: str, idx: int, duration: float, narration: str, on_screen: str, mood: str, visual: str, data: dict | None = None) -> ScenePlan:
    return ScenePlan(
        id=f"scene_{idx:03d}",
        type=type_ if type_ in SCENE_TYPES else "text_card",
        title=on_screen,
        duration=duration,
        narration=narration,
        on_screen_text=on_screen,
        mood=mood,
        visual_description=visual,
        animation=["fade_in", "slide_up", "scale_in", "draw_on"][idx % 4],
        transition="fade",
        data=data or {},
    )


def template_plan(brief: str, duration: float = 60, style: str = "dreamy", story_type: str | None = None) -> StoryPlan:
    story_type = story_type or _detect_type(brief)
    sentences = _sentences(brief) or [brief]
    title = _title_from(brief, story_type)
    n = max(4, min(8, 3 + len(sentences)))
    per = max(3.0, duration / n)
    mood = {"romance": "love", "birthday": "happy", "travel": "nostalgia", "documentary": "nostalgia",
            "educational": "calm", "advertisement": "hope", "presentation": "calm",
            "data_story": "calm", "motivational": "hope"}.get(story_type, "calm")
    scenes: list[ScenePlan] = [
        _scene("title", 1, per * 0.8, f"{title}.", title, mood, "An elegant animated title card", {"subtitle": sentences[0][:90], "kicker": "A SHORT FILM"}),
    ]
    body = sentences[1:] or sentences
    if story_type in ("romance", "documentary", "birthday"):
        scenes.append(_scene("memory", 2, per, body[0], "The moments we keep", mood,
                             "Polaroid memories drifting into view", {"memories": [{"caption": s[:60], "date": ""} for s in body[:3]]}))
    elif story_type in ("travel",):
        scenes.append(_scene("location", 2, per, body[0], "Where it began", mood,
                             "A map pin dropping onto a dreamy landscape", {"place": title, "subtitle": body[0][:60]}))
    elif story_type in ("data_story", "presentation"):
        scenes.append(_scene("chart", 2, per, body[0], "The numbers", mood,
                             "Clean animated bar chart", {"chart": {"labels": ["Jan", "Feb", "Mar", "Apr"], "values": [32, 48, 41, 67], "unit": "", "kind": "bar"}}))
    elif story_type in ("educational",):
        scenes.append(_scene("diagram", 2, per, body[0], "How it connects", mood,
                             "A central idea with connected nodes", {"center": title, "nodes": [{"label": s[:18]} for s in body[:4]]}))
    else:
        scenes.append(_scene("text_card", 2, per, body[0], "It starts here", mood,
                             "A calm typographic card", {"body": " ".join(body[:2])[:220], "kicker": "THE BEGINNING"}))

    middle = body[1:4] or body
    if len(middle) >= 2:
        scenes.append(_scene("bullet_list", 3, per, " ".join(middle[:2]), "What mattered", mood,
                             "A list of key moments", {"bullets": [s[:70] for s in middle[:4]]}))
    scenes.append(_scene("quote", len(scenes) + 1, per * 0.9, body[min(2, len(body) - 1)], "A line to remember", mood,
                         "A large serif quote on a soft gradient", {"quote": body[min(2, len(body) - 1)][:140], "author": ""}))
    if story_type in ("romance", "documentary", "birthday", "personal_story"):
        scenes.append(_scene("character_story", len(scenes) + 1, per, body[-1], "Us", mood,
                             "A recurring character in a warm landscape", {"speech": body[-1][:80], "characters": [{"name": "Alex", "pose": "waving", "expression": "happy"}]}))
    scenes.append(_scene("outro", len(scenes) + 1, per * 0.8, "Thank you for watching.", "Thank you for watching", mood,
                         "A warm closing card", {"subtitle": "Made with SVG Studio"}))
    return StoryPlan(title=title, type=story_type, duration=duration, style=style, scenes=scenes)


def template_memory_plan(memories: list[dict], style: str = "nostalgic") -> StoryPlan:
    title = memories[0].get("title", "Our Memories") if memories else "Our Memories"
    per = 6.0
    scenes: list[ScenePlan] = [
        _scene("title", 1, 5, f"Some moments deserve to be remembered. {title}.", title, "love",
               "A soft title card", {"subtitle": "A collection of memories", "kicker": "THE MEMORY SHELF"}),
    ]
    for i, mem in enumerate(memories[:8]):
        caption = mem.get("title") or ""
        date = mem.get("happened_on") or ""
        text = mem.get("text") or mem.get("description") or caption
        scenes.append(_scene("memory", i + 2, per, text, caption, mem.get("mood", "nostalgia"),
                             f"A memory from {mem.get('location', 'somewhere special')}",
                             {"memories": [{"caption": caption, "date": date}]}))
    if len(memories) > 1:
        scenes.append(_scene("timeline", len(scenes) + 1, 7, "Every moment, in order.", "Our timeline", "nostalgia",
                             "A timeline of memories", {"events": [{"date": m.get("happened_on", ""), "label": m.get("title", "")[:30]} for m in memories[:6]]}))
    scenes.append(_scene("outro", len(scenes) + 1, 5, "To many more.", "To many more", "love",
                         "A closing card", {"subtitle": "Made with SVG Studio"}))
    total = sum(s.duration for s in scenes)
    return StoryPlan(title=title, type="personal_story", duration=total, style=style, scenes=scenes)
