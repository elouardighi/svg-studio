"""The AI story-plan path, exercised with mocked provider HTTP responses.

This covers the real orchestration: understanding -> plan -> validation/repair ->
script polish -> normalized plan, without any network or API key.
"""
import json

import httpx
import pytest
from sqlalchemy import select

from app.core.crypto import encrypt_secret
from app.core.security import hash_password
from app.db.models import AiProvider, TaskRoute, User
from app.schemas.story import BriefIn
from app.services.ai import openai_compat
from app.services.story.engine import generate_plan, generate_story
from app.schemas.story import GenerateStoryIn

PLAN = {
    "title": "The Coffee Shop",
    "type": "romance",
    "duration": 24,
    "style": "dreamy",
    "palette": {},
    "characters": [{"name": "Maya", "role": "partner", "description": "warm and curious"}],
    "scenes": [
        {"id": "s1", "type": "title", "title": "The Coffee Shop", "duration": 6, "narration": "It started with coffee.",
         "on_screen_text": "The Coffee Shop", "mood": "love", "visual_description": "A warm title card",
         "animation": "fade_in", "transition": "fade", "data": {"subtitle": "Lisbon, 2019"}},
        {"id": "s2", "type": "timeline", "title": "Our moments", "duration": 10, "narration": "Every small moment counted.",
         "on_screen_text": "Our moments", "mood": "nostalgia", "visual_description": "A timeline",
         "animation": "slide_up", "transition": "fade", "data": {"events": [{"date": "2019", "label": "We met"}, {"date": "2021", "label": "We moved"}]}},
        {"id": "s3", "type": "outro", "title": "Thank you", "duration": 8, "narration": "Here's to more.",
         "on_screen_text": "Thank you", "mood": "hope", "visual_description": "A closing card",
         "animation": "scale_in", "transition": "fade", "data": {"subtitle": "Made with SVG Studio"}},
    ],
}

ANALYSIS = {"subject": "a relationship", "audience": "friends", "tone": "warm", "story_type": "romance",
            "emotion": "love", "characters": ["Maya"], "events": ["coffee"], "timeline": "2019-2024",
            "visual_direction": "dreamy", "suggested_duration": 30}


@pytest.fixture()
def ai_user(db):
    import uuid

    user = User(email=f"ai-story-{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password("password123"))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _provider(db, user):
    p = AiProvider(user_id=user.id, name="Mock AI", kind="openai_compatible",
                   base_url="http://localhost:4321/v1", api_key_encrypted=encrypt_secret("sk-mock"))
    db.add(p)
    db.commit()
    db.refresh(p)
    for task in ("story_plan", "script"):
        db.add(TaskRoute(user_id=user.id, task=task, provider_id=p.id, model_name="mock-model"))
    db.commit()
    return p


def _install(monkeypatch, handler):
    real_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(openai_compat.httpx, "Client", factory)


def _system_of(request: httpx.Request) -> str:
    body = json.loads(request.content)
    return body["messages"][0]["content"] if body.get("messages") else ""


def _ok(content: str) -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 20},
    })


def test_ai_plan_is_validated_and_polished(db, ai_user, monkeypatch):
    _provider(db, ai_user)
    script_calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        system = _system_of(request)
        if "analyze a creative brief" in system:
            return _ok(json.dumps(ANALYSIS))
        if "story director" in system:
            return _ok(json.dumps(PLAN))
        if "script editor" in system:
            script_calls["n"] += 1
            return _ok(json.dumps({"scenes": [
                {"id": "s1", "narration": "Polished narration one.", "on_screen_text": "Coffee"},
                {"id": "s2", "narration": "Polished narration two.", "on_screen_text": "Moments"},
            ]}))
        return httpx.Response(404, json={"error": "unexpected"})

    _install(monkeypatch, handler)
    result = generate_plan(db, ai_user, BriefIn(brief="A story about us", duration=30, consent_cloud=True))
    assert result.engine == "ai"
    assert result.provider == "Mock AI"
    assert len(result.plan.scenes) == 3
    assert abs(result.plan.duration - 30) < 1.5  # normalized to the requested duration
    assert result.plan.scenes[0].narration == "Polished narration one."
    assert script_calls["n"] == 1


def test_ai_plan_repair_after_invalid_json(db, ai_user, monkeypatch):
    _provider(db, ai_user)
    attempts = {"plan": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        system = _system_of(request)
        if "analyze a creative brief" in system:
            return _ok(json.dumps(ANALYSIS))
        if "story director" in system:
            attempts["plan"] += 1
            if attempts["plan"] == 1:
                return _ok('{"title": "Broken", "scenes": "not-a-list"}')
            return _ok(json.dumps(PLAN))
        if "script editor" in system:
            return _ok('{"scenes": []}')
        return httpx.Response(404)

    _install(monkeypatch, handler)
    result = generate_plan(db, ai_user, BriefIn(brief="A story", duration=24, consent_cloud=True))
    assert result.engine == "ai"
    assert attempts["plan"] == 2
    assert len(result.plan.scenes) == 3


def test_ai_failure_falls_back_to_template(db, ai_user, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ai_max_retries", 0)
    _provider(db, ai_user)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    _install(monkeypatch, handler)
    result = generate_plan(db, ai_user, BriefIn(brief="A story about a rainy day", duration=20, consent_cloud=True))
    assert result.engine == "template"
    assert result.warnings and "template engine" in result.warnings[0].lower()


def test_ai_generation_creates_project_and_scenes(db, ai_user, monkeypatch):
    _provider(db, ai_user)

    def handler(request: httpx.Request) -> httpx.Response:
        system = _system_of(request)
        if "analyze a creative brief" in system:
            return _ok(json.dumps(ANALYSIS))
        if "story director" in system:
            return _ok(json.dumps(PLAN))
        if "script editor" in system:
            return _ok('{"scenes": []}')
        return httpx.Response(404)

    _install(monkeypatch, handler)
    project, result = generate_story(db, ai_user, GenerateStoryIn(brief="Our coffee story", duration=24, consent_cloud=True))
    assert project.id
    assert result.engine == "ai"
    scenes = db.query(__import__("app.db.models", fromlist=["Scene"]).Scene).filter_by(project_id=project.id).all()
    assert len(scenes) == 3
    assert scenes[0].document["layers"], "AI plan scenes were drawn"
    assert project.plan["title"] == "The Coffee Shop"
    # The character from the plan was added to the library.
    from app.db.models import Character

    char = db.scalar(select(Character).where(Character.user_id == ai_user.id, Character.name == "Maya"))
    assert char is not None and char.poses
