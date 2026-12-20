"""AI provider tests with mocked HTTP responses (no network, no keys)."""
import json

import httpx
import pytest
from sqlalchemy import select

from app.core.crypto import encrypt_secret
from app.db.models import AiProvider, Generation, TaskRoute, UsageStat, User
from app.services.ai import openai_compat
from app.services.ai.base import ChatMessage, ChatParams
from app.services.ai.manager import NoProviderConfigured, chat, resolve_targets
from app.services.ai.openai_compat import OpenAICompatibleAdapter


def _mock_transport(handler):
    real_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    return factory


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/models"):
        return httpx.Response(200, json={"data": [{"id": "mock-model"}, {"id": "mock-model-json"}]})
    if request.url.path.endswith("/chat/completions"):
        body = json.loads(request.content)
        if request.url.port == 1111:
            return httpx.Response(401, json={"error": {"message": "bad key"}})
        return httpx.Response(200, json={
            "model": body["model"],
            "choices": [{"message": {"content": '{"title": "Mocked"}'}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7},
        })
    return httpx.Response(404, json={"error": "not found"})


@pytest.fixture()
def mock_http(monkeypatch):
    monkeypatch.setattr(openai_compat.httpx, "Client", _mock_transport(_handler))


def test_openai_compatible_chat_and_models(mock_http):
    adapter = OpenAICompatibleAdapter("Mock", "http://localhost:1234/v1", api_key="sk-test")
    models = adapter.list_models()
    assert [m.id for m in models] == ["mock-model", "mock-model-json"]
    result = adapter.chat(
        [ChatMessage("system", "You are a test"), ChatMessage("user", "Say hi")],
        "mock-model", ChatParams(temperature=0, json_mode=True),
    )
    assert result.text == '{"title": "Mocked"}'
    assert result.prompt_tokens == 11 and result.completion_tokens == 7
    assert result.provider == "Mock"


def test_openai_compatible_http_error(mock_http):
    from app.services.ai.base import AIProviderError

    adapter = OpenAICompatibleAdapter("Bad", "http://localhost:1111/v1", api_key="wrong")
    with pytest.raises(AIProviderError) as exc:
        adapter.chat([ChatMessage("user", "hi")], "mock-model", ChatParams())
    assert exc.value.status_code == 401


def _make_provider(db, user, name, port):
    p = AiProvider(user_id=user.id, name=name, kind="openai_compatible",
                   base_url=f"http://localhost:{port}/v1", api_key_encrypted=encrypt_secret("sk-x"))
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def test_manager_routing_and_usage(db, mock_http, user_token):
    client, _ = (None, None)
    user = db.scalar(select(User).limit(1))
    if user is None:
        from app.core.security import hash_password

        user = User(email="ai@example.com", password_hash=hash_password("password123"))
        db.add(user)
        db.commit()
        db.refresh(user)
    provider = _make_provider(db, user, "Mock Provider", 2222)
    route = TaskRoute(user_id=user.id, task="story_plan", provider_id=provider.id, model_name="mock-model")
    db.add(route)
    db.commit()

    targets = resolve_targets(db, user.id, "story_plan")
    assert targets[0].provider.name == "Mock Provider"

    result = chat(db, user.id, "story_plan", [ChatMessage("user", "plan it")], json_mode=True)
    assert "Mocked" in result.text
    gen = db.scalar(select(Generation).where(Generation.user_id == user.id))
    assert gen is not None and gen.status == "completed"

    usage = db.scalar(select(UsageStat).where(UsageStat.user_id == user.id))
    assert usage is not None and usage.requests >= 1 and usage.prompt_tokens >= 11


def test_manager_fallback_on_auth_error(db, mock_http):
    from app.core.security import hash_password

    user = User(email="fallback@example.com", password_hash=hash_password("password123"))
    db.add(user)
    db.commit()
    db.refresh(user)
    bad = _make_provider(db, user, "Bad", 1111)
    good = _make_provider(db, user, "Good", 2222)
    db.add(TaskRoute(user_id=user.id, task="script", provider_id=bad.id, model_name="mock-model",
                     fallback_provider_id=good.id, fallback_model="mock-model"))
    db.commit()
    result = chat(db, user.id, "script", [ChatMessage("user", "write")])
    assert result.provider == "Good"
    errors = db.scalars(select(Generation).where(Generation.user_id == user.id, Generation.status == "error")).all()
    assert len(errors) == 1  # the failed primary attempt is recorded


def test_no_provider_configured(db):
    from app.core.security import hash_password

    user = User(email="noprovider@example.com", password_hash=hash_password("password123"))
    db.add(user)
    db.commit()
    db.refresh(user)
    with pytest.raises(NoProviderConfigured):
        resolve_targets(db, user.id, "story_plan")
