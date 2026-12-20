import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.core.config import settings
from app.core.crypto import encrypt_secret, mask_secret, decrypt_secret
from app.core.ssrf import UnsafeURLError, is_local_url, validate_outbound_url
from app.db.models import AiProvider, Generation, ModelConfig, TaskRoute, UsageStat, User
from app.db.session import SessionLocal, get_db
from app.schemas.ai import (
    DiscoveredModel,
    GenerationOut,
    ModelOut,
    ProviderCreate,
    ProviderOut,
    ProviderPreset,
    ProviderTestOut,
    ProviderUpdate,
    RouteOut,
    RouteUpsert,
    UsageOut,
)
from app.services.ai.base import AIProviderError, ChatMessage, ChatParams, infer_capabilities
from app.services.ai.manager import (
    build_adapter,
    discover_models,
    resolve_targets,
    stream_chat,
    test_provider,
)
from app.services.ai.presets import PRESETS
from app.services.ai.tasks import TASK_KEYS

router = APIRouter(prefix="/providers", tags=["providers"])
ai_router = APIRouter(tags=["ai"])


def _provider_out(p: AiProvider) -> ProviderOut:
    hint = ""
    if p.api_key_encrypted:
        try:
            hint = mask_secret(decrypt_secret(p.api_key_encrypted))
        except ValueError:
            hint = "••••"
    return ProviderOut(
        id=p.id, name=p.name, kind=p.kind, base_url=p.base_url, is_local=p.is_local,
        enabled=p.enabled, has_api_key=bool(p.api_key_encrypted), api_key_hint=hint,
        headers=p.headers or {}, last_status=p.last_status or {}, created_at=p.created_at,
    )


def _validate_url(url: str) -> None:
    try:
        validate_outbound_url(url)
    except UnsafeURLError as exc:
        raise HTTPException(422, f"Unsafe provider URL: {exc}")


@router.get("/presets", response_model=list[ProviderPreset])
def presets():
    return PRESETS


@router.get("", response_model=list[ProviderOut])
def list_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AiProvider).where(AiProvider.user_id == user.id).order_by(AiProvider.created_at)).all()
    return [_provider_out(p) for p in rows]


@router.post("", response_model=ProviderOut, status_code=201)
def create_provider(data: ProviderCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _validate_url(data.base_url)
    provider = AiProvider(
        user_id=user.id, name=data.name, kind=data.kind, base_url=data.base_url.rstrip("/"),
        api_key_encrypted=encrypt_secret(data.api_key) if data.api_key else "",
        headers=data.headers or {}, is_local=data.is_local or is_local_url(data.base_url),
        enabled=data.enabled,
    )
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return _provider_out(provider)


@router.patch("/{provider_id}", response_model=ProviderOut)
def update_provider(provider_id: str, data: ProviderUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    payload = data.model_dump(exclude_unset=True)
    if "base_url" in payload and payload["base_url"]:
        _validate_url(payload["base_url"])
        payload["base_url"] = payload["base_url"].rstrip("/")
    if "api_key" in payload:
        key = payload.pop("api_key")
        if key:
            provider.api_key_encrypted = encrypt_secret(key)
    for key, value in payload.items():
        setattr(provider, key, value)
    db.commit()
    db.refresh(provider)
    return _provider_out(provider)


@router.delete("/{provider_id}", status_code=204)
def delete_provider(provider_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    db.query(TaskRoute).filter(TaskRoute.user_id == user.id, TaskRoute.provider_id == provider.id).update(
        {TaskRoute.provider_id: None, TaskRoute.model_name: ""}
    )
    db.delete(provider)
    db.commit()
    return None


@router.post("/{provider_id}/test", response_model=ProviderTestOut)
def test_provider_endpoint(provider_id: str, payload: dict | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    result = test_provider(provider)
    model = (payload or {}).get("model")
    if model:
        try:
            adapter = build_adapter(provider)
            res = adapter.chat(
                [ChatMessage("user", "Reply with exactly: OK")], model,
                ChatParams(max_tokens=8, temperature=0),
            )
            result = {**result, "ok": True, "detail": f"{result.get('detail', '')} Chat test: {res.text.strip()[:40]!r}".strip()}
        except AIProviderError as exc:
            result = {**result, "ok": False, "detail": f"Chat test failed: {exc.message[:300]}"}
    provider.last_status = {**result, "checked_at": datetime.now(timezone.utc).isoformat()}
    db.commit()
    return ProviderTestOut(**{k: result.get(k) for k in ("ok", "latency_ms", "detail", "models_found")})


@router.get("/{provider_id}/models", response_model=list[DiscoveredModel])
def list_live_models(provider_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    try:
        models = discover_models(provider)
    except AIProviderError as exc:
        raise HTTPException(502, exc.message[:500])
    return [
        DiscoveredModel(id=m.id, capabilities=infer_capabilities(m.id, provider.kind), context_window=m.context_window)
        for m in models
    ]


@router.post("/{provider_id}/models/discover", response_model=list[ModelOut])
def discover_and_store(provider_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    try:
        models = discover_models(provider)
    except AIProviderError as exc:
        raise HTTPException(502, exc.message[:500])
    existing = {m.model_name: m for m in db.scalars(select(ModelConfig).where(ModelConfig.provider_id == provider.id)).all()}
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for info in models:
        row = existing.get(info.id)
        caps = infer_capabilities(info.id, provider.kind)
        if row is None:
            row = ModelConfig(provider_id=provider.id, model_name=info.id, display_name=info.id)
            db.add(row)
        row.capabilities = {**caps, **(row.capabilities or {})} if row.capabilities else caps
        row.context_window = row.context_window or info.context_window or caps.get("max_context")
        row.discovered_at = now
    db.commit()
    return db.scalars(select(ModelConfig).where(ModelConfig.provider_id == provider.id).order_by(ModelConfig.model_name)).all()


@router.get("/{provider_id}/models/stored", response_model=list[ModelOut])
def stored_models(provider_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    return db.scalars(select(ModelConfig).where(ModelConfig.provider_id == provider.id).order_by(ModelConfig.model_name)).all()


@router.patch("/{provider_id}/models/{model_id}", response_model=ModelOut)
def update_model(provider_id: str, model_id: str, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    provider = owned(db, AiProvider, provider_id, user)
    model = db.get(ModelConfig, model_id)
    if model is None or model.provider_id != provider.id:
        raise HTTPException(404, "Model not found")
    if "capabilities" in payload and isinstance(payload["capabilities"], dict):
        model.capabilities = {**(model.capabilities or {}), **payload["capabilities"]}
    for key in ("context_window", "max_output", "enabled", "display_name"):
        if key in payload:
            setattr(model, key, payload[key])
    db.commit()
    db.refresh(model)
    return model


# --- task routing ----------------------------------------------------------

@ai_router.get("/routes", response_model=list[RouteOut])
def list_routes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(TaskRoute).where(TaskRoute.user_id == user.id).order_by(TaskRoute.task)).all()


@ai_router.put("/routes", response_model=RouteOut)
def upsert_route(data: RouteUpsert, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.task not in TASK_KEYS:
        raise HTTPException(422, f"Unknown task. Valid tasks: {', '.join(TASK_KEYS)}")
    if data.provider_id:
        owned(db, AiProvider, data.provider_id, user)
    if data.fallback_provider_id:
        owned(db, AiProvider, data.fallback_provider_id, user)
    route = db.scalar(select(TaskRoute).where(TaskRoute.user_id == user.id, TaskRoute.task == data.task))
    if route is None:
        route = TaskRoute(user_id=user.id, task=data.task)
        db.add(route)
    route.provider_id = data.provider_id
    route.model_name = data.model_name
    route.params = data.params
    route.fallback_provider_id = data.fallback_provider_id
    route.fallback_model = data.fallback_model
    db.commit()
    db.refresh(route)
    return route


@ai_router.delete("/routes/{task}", status_code=204)
def delete_route(task: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    route = db.scalar(select(TaskRoute).where(TaskRoute.user_id == user.id, TaskRoute.task == task))
    if route:
        db.delete(route)
        db.commit()
    return None


# --- generations & usage ---------------------------------------------------

@ai_router.get("/generations", response_model=list[GenerationOut])
def list_generations(limit: int = Query(50, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Generation).where(Generation.user_id == user.id).order_by(Generation.created_at.desc()).limit(limit)
    ).all()


@ai_router.get("/usage", response_model=list[UsageOut])
def usage(days: int = Query(30, ge=1, le=365), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).date()
    return db.scalars(
        select(UsageStat).where(UsageStat.user_id == user.id, UsageStat.day >= since).order_by(UsageStat.day.desc())
    ).all()


class StreamIn(BaseModel):
    task: str = "chat"
    messages: list[dict]
    overrides: dict = {}


@ai_router.post("/generations/stream")
def stream_generation(data: StreamIn, user: User = Depends(get_current_user)):
    if data.task not in TASK_KEYS:
        raise HTTPException(422, "Unknown task")
    messages = [ChatMessage(role=m.get("role", "user"), content=str(m.get("content", ""))) for m in data.messages]

    def generator():
        db = SessionLocal()
        try:
            for chunk in stream_chat(db, user.id, data.task, messages, overrides=data.overrides):
                yield chunk
        except Exception as exc:  # noqa: BLE001 - stream errors as text
            yield f"\n[error] {str(exc)[:300]}"
        finally:
            db.close()

    return StreamingResponse(generator(), media_type="text/plain; charset=utf-8")


@ai_router.get("/tasks")
def list_tasks():
    from app.services.ai.tasks import TASKS

    return [{"key": k, "label": v} for k, v in TASKS.items()]
