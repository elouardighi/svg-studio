from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, hash_api_key
from app.db.models import ApiKey, Asset, ExportJob, RenderJob, User
from app.db.session import get_db
from app.services.storage.service import get_storage

router = APIRouter(tags=["files"])


def _user_from_request(request: Request, token: str | None, db: Session) -> User | None:
    raw = token or ""
    if not raw:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            raw = auth[7:].strip()
    if not raw:
        return None
    if raw.startswith("svg_"):
        key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(raw)))
        if key is None or key.revoked_at is not None:
            return None
        return db.get(User, key.user_id)
    payload = decode_access_token(raw)
    if not payload or not payload.get("sub"):
        return None
    return db.get(User, payload["sub"])


@router.get("/files/{key:path}")
def serve_file(key: str, request: Request, token: str | None = Query(None), db: Session = Depends(get_db)):
    """Serve stored files (assets, renders, exports) to their owner only."""
    user = _user_from_request(request, token, db)
    if user is None:
        raise HTTPException(401, "Not authenticated")
    owned = (
        db.scalar(select(Asset).where(Asset.storage_key == key, Asset.user_id == user.id))
        or db.scalar(select(RenderJob).where(RenderJob.output_path == key, RenderJob.user_id == user.id))
        or db.scalar(select(ExportJob).where(ExportJob.path == key, ExportJob.user_id == user.id))
    )
    if owned is None:
        raise HTTPException(404, "File not found")
    storage = get_storage()
    path = storage.local_path(key)
    if path is None:
        return RedirectResponse(storage.url(key))
    if not path.exists():
        raise HTTPException(404, "File missing from storage")
    media_type = getattr(owned, "mime", None) or "application/octet-stream"
    return FileResponse(path, media_type=media_type)
