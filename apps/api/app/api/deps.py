from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, hash_api_key
from app.db.models import ApiKey, AuditLog, User
from app.db.session import get_db


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _user_from_api_key(db: Session, raw: str, method: str = "GET") -> User:
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(raw)))
    if key is None or key.revoked_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    scopes = set(key.scopes or [])
    if scopes:
        if method in ("GET", "HEAD", "OPTIONS"):
            if not scopes & {"read", "write"}:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "This API key has no read scope")
        elif "write" not in scopes:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This API key has no write scope")
    key.last_used_at = _now()
    db.commit()
    user = db.get(User, key.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inactive user")
    return user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return _user_from_api_key(db, api_key, request.method)
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    token = auth[7:].strip()
    if token.startswith("svg_"):
        return _user_from_api_key(db, token, request.method)
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inactive user")
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    try:
        return get_current_user(request, db)
    except HTTPException:
        return None


def ws_user(token: str = Query(...), db: Session = Depends(get_db)) -> User:
    if token.startswith("svg_"):
        return _user_from_api_key(db, token)
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inactive user")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ("owner", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin role required")
    return user


def audit(db: Session, user_id: str | None, action: str, target: str = "", meta: dict | None = None, ip: str = "") -> None:
    db.add(AuditLog(user_id=user_id, action=action, target=target[:255], meta=meta or {}, ip=ip[:64], created_at=_now()))
    db.commit()


def client_ip(request: Request) -> str:
    return (request.client.host if request.client else "") or ""


def owned(db: Session, model, obj_id: str, user: User):
    obj = db.get(model, obj_id)
    if obj is None or getattr(obj, "user_id", None) != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} not found")
    return obj
