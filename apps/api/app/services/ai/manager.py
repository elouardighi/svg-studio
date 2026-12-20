"""Provider manager: adapter construction, routing, fallback, usage tracking.

Nothing here is provider-specific. Every call resolves a route from the database,
builds an adapter for the configured provider kind, and records what happened.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.db.models import AiProvider, Generation, ModelConfig, TaskRoute, UsageStat
from app.services.ai.anthropic import AnthropicAdapter
from app.services.ai.base import (
    AIAdapter,
    AIProviderError,
    ChatMessage,
    ChatParams,
    ChatResult,
    ModelInfo,
    infer_capabilities,
)
from app.services.ai.gemini import GeminiAdapter
from app.services.ai.openai_compat import OpenAICompatibleAdapter

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


class NoProviderConfigured(Exception):
    """Raised when the user has no usable AI provider for a task."""


@dataclass
class RouteTarget:
    provider: AiProvider
    model: str
    params: ChatParams


def build_adapter(provider: AiProvider) -> AIAdapter:
    key = decrypt_secret(provider.api_key_encrypted) if provider.api_key_encrypted else ""
    common = dict(
        provider_name=provider.name,
        base_url=provider.base_url,
        api_key=key,
        headers=provider.headers or {},
        timeout=settings.ai_request_timeout,
    )
    if provider.kind == "anthropic":
        return AnthropicAdapter(**common)
    if provider.kind == "gemini":
        return GeminiAdapter(**common)
    return OpenAICompatibleAdapter(**common)


def test_provider(provider: AiProvider) -> dict:
    started = time.monotonic()
    try:
        adapter = build_adapter(provider)
        models = adapter.list_models()
        latency = int((time.monotonic() - started) * 1000)
        return {
            "ok": True,
            "latency_ms": latency,
            "detail": f"Connected. {len(models)} model(s) available.",
            "models_found": len(models),
        }
    except AIProviderError as exc:
        return {
            "ok": False,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "detail": exc.message,
        }
    except Exception as exc:  # noqa: BLE001 - surface any connection problem
        return {
            "ok": False,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "detail": f"{type(exc).__name__}: {exc}",
        }


def discover_models(provider: AiProvider) -> list[ModelInfo]:
    return build_adapter(provider).list_models()


def resolve_targets(db: Session, user_id: str, task: str) -> list[RouteTarget]:
    routes = db.scalars(
        select(TaskRoute).where(TaskRoute.user_id == user_id, TaskRoute.task == task)
    ).all()
    providers = {
        p.id: p
        for p in db.scalars(
            select(AiProvider).where(AiProvider.user_id == user_id, AiProvider.enabled.is_(True))
        ).all()
    }
    targets: list[RouteTarget] = []
    for route in routes:
        provider = providers.get(route.provider_id or "")
        if provider and route.model_name:
            targets.append(RouteTarget(provider, route.model_name, ChatParams.from_dict(route.params)))
        fallback = providers.get(route.fallback_provider_id or "")
        if fallback and route.fallback_model:
            targets.append(RouteTarget(fallback, route.fallback_model, ChatParams.from_dict(route.params)))

    if not targets and providers:
        # No explicit route: use the first enabled provider and its first known model.
        for provider in providers.values():
            model = db.scalar(
                select(ModelConfig).where(
                    ModelConfig.provider_id == provider.id, ModelConfig.enabled.is_(True)
                )
            )
            if model:
                targets.append(RouteTarget(provider, model.model_name, ChatParams()))
                break
    if not targets:
        raise NoProviderConfigured(
            "No AI provider configured. Add one in Settings → AI Providers, or use the built-in template engine."
        )
    return targets


def _record_usage(db: Session, user_id: str, task: str, provider: str, model: str, result: ChatResult | None, error: str, latency_ms: int, project_id: str | None) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    generation = Generation(
        user_id=user_id,
        project_id=project_id,
        task=task,
        provider_name=provider,
        model=model,
        status="error" if error else "completed",
        prompt_tokens=result.prompt_tokens if result else 0,
        completion_tokens=result.completion_tokens if result else 0,
        latency_ms=latency_ms,
        error=error[:2000],
        request_meta={"at": now.isoformat()},
        created_at=now,
    )
    db.add(generation)
    if result is not None:
        day = now.date()
        stat = db.scalar(
            select(UsageStat).where(
                UsageStat.user_id == user_id,
                UsageStat.day == day,
                UsageStat.provider == provider,
                UsageStat.model == model,
                UsageStat.task == task,
            )
        )
        if stat is None:
            stat = UsageStat(
                user_id=user_id, day=day, provider=provider, model=model, task=task,
                requests=0, prompt_tokens=0, completion_tokens=0, cost_estimate=0.0,
            )
            db.add(stat)
        stat.requests += 1
        stat.prompt_tokens += result.prompt_tokens
        stat.completion_tokens += result.completion_tokens
    db.commit()


def chat(
    db: Session,
    user_id: str,
    task: str,
    messages: list[ChatMessage],
    *,
    json_mode: bool | None = None,
    project_id: str | None = None,
    overrides: dict | None = None,
) -> ChatResult:
    """Run a chat completion for a task with retries and provider fallback."""
    targets = resolve_targets(db, user_id, task)
    from app.services.ai.tasks import JSON_TASKS

    want_json = json_mode if json_mode is not None else task in JSON_TASKS
    errors: list[str] = []
    for target in targets:
        params = ChatParams.from_dict({**vars(target.params), **(overrides or {})})
        if want_json:
            params.json_mode = True
        attempts = 1 + max(0, settings.ai_max_retries)
        for attempt in range(attempts):
            started = time.monotonic()
            try:
                adapter = build_adapter(target.provider)
                result = adapter.chat(messages, target.model, params)
                latency = int((time.monotonic() - started) * 1000)
                result.latency_ms = latency
                _record_usage(db, user_id, task, target.provider.name, result.model or target.model, result, "", latency, project_id)
                return result
            except AIProviderError as exc:
                latency = int((time.monotonic() - started) * 1000)
                errors.append(f"{target.provider.name}/{target.model}: {exc.message}")
                retryable = exc.status_code in RETRYABLE_STATUS or exc.status_code is None
                if not retryable or attempt == attempts - 1:
                    _record_usage(db, user_id, task, target.provider.name, target.model, None, exc.message, latency, project_id)
                    break
                time.sleep(min(4.0, 0.5 * (2**attempt)))
    raise AIProviderError("All AI providers failed: " + " | ".join(errors[-4:]))


def stream_chat(
    db: Session,
    user_id: str,
    task: str,
    messages: list[ChatMessage],
    *,
    overrides: dict | None = None,
):
    """Yield text chunks. Falls back to a single chunk when a provider cannot stream."""
    targets = resolve_targets(db, user_id, task)
    target = targets[0]
    params = ChatParams.from_dict({**vars(target.params), **(overrides or {})})
    params.stream = True
    adapter = build_adapter(target.provider)
    try:
        yielded = False
        for chunk in adapter.stream_chat(messages, target.model, params):
            yielded = True
            yield chunk
        if not yielded:
            result = adapter.chat(messages, target.model, params)
            yield result.text
    except AIProviderError:
        result = chat(db, user_id, task, messages, overrides=overrides)
        yield result.text
