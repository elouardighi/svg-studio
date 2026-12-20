import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.crypto import encrypt_secret
from app.core.security import generate_api_key
from app.db.models import ApiKey, User, UserSetting, Webhook
from app.db.session import get_db
from app.schemas.auth import (
    ApiKeyCreated,
    ApiKeyIn,
    ApiKeyOut,
    SettingIn,
    SettingOut,
    WebhookIn,
    WebhookOut,
)

router = APIRouter(tags=["account"])


# --- API keys --------------------------------------------------------------

@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())).all()


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_api_key(data: ApiKeyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    full, prefix, key_hash = generate_api_key()
    key = ApiKey(user_id=user.id, name=data.name, prefix=prefix, key_hash=key_hash, scopes=data.scopes)
    db.add(key)
    db.commit()
    db.refresh(key)
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), key=full)


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(key_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    key = db.get(ApiKey, key_id)
    if key is None or key.user_id != user.id:
        raise HTTPException(404, "API key not found")
    from app.db.base import utcnow

    key.revoked_at = utcnow()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- webhooks --------------------------------------------------------------

@router.get("/webhooks", response_model=list[WebhookOut])
def list_webhooks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Webhook).where(Webhook.user_id == user.id)).all()


@router.post("/webhooks", status_code=status.HTTP_201_CREATED)
def create_webhook(data: WebhookIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.core.ssrf import UnsafeURLError, validate_outbound_url

    try:
        validate_outbound_url(data.url, allow_private=False)
    except UnsafeURLError as exc:
        raise HTTPException(422, f"Unsafe webhook URL: {exc}")
    secret = secrets.token_urlsafe(24)
    hook = Webhook(user_id=user.id, url=data.url, events=data.events, enabled=data.enabled,
                   secret_encrypted=encrypt_secret(secret))
    db.add(hook)
    db.commit()
    db.refresh(hook)
    return {"webhook": WebhookOut.model_validate(hook).model_dump(), "secret": secret}


@router.delete("/webhooks/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_webhook(webhook_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    hook = db.get(Webhook, webhook_id)
    if hook is None or hook.user_id != user.id:
        raise HTTPException(404, "Webhook not found")
    db.delete(hook)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- settings --------------------------------------------------------------

@router.get("/settings", response_model=list[SettingOut])
def list_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserSetting).where(UserSetting.user_id == user.id)).all()
    return [SettingOut(key=r.key, value=r.value) for r in rows]


@router.put("/settings", response_model=SettingOut)
def upsert_setting(data: SettingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(UserSetting).where(UserSetting.user_id == user.id, UserSetting.key == data.key))
    if row is None:
        row = UserSetting(user_id=user.id, key=data.key, value=data.value)
        db.add(row)
    else:
        row.value = data.value
    db.commit()
    return SettingOut(key=row.key, value=row.value)


@router.delete("/settings/{key}", status_code=status.HTTP_204_NO_CONTENT)
def delete_setting(key: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(UserSetting).where(UserSetting.user_id == user.id, UserSetting.key == key))
    if row:
        db.delete(row)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
