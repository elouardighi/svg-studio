import asyncio
import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.security import decode_access_token, hash_api_key
from app.db.models import ApiKey, RenderJob, User
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)
router = APIRouter()

TERMINAL = {"completed", "failed", "cancelled", "interrupted"}


def _user_from_token(db, token: str) -> User | None:
    if not token:
        return None
    if token.startswith("svg_"):
        key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(token)))
        if key is None or key.revoked_at is not None:
            return None
        return db.get(User, key.user_id)
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    return db.get(User, payload["sub"])


@router.websocket("/ws/renders/{job_id}")
async def render_progress(websocket: WebSocket, job_id: str, token: str = Query("")):
    db = SessionLocal()
    try:
        user = _user_from_token(db, token)
        job = db.get(RenderJob, job_id)
        if user is None or job is None or job.user_id != user.id:
            await websocket.close(code=4403)
            return
        await websocket.accept()
        while True:
            db.expire_all()
            job = db.get(RenderJob, job_id)
            if job is None:
                await websocket.send_json({"status": "gone"})
                break
            await websocket.send_json({
                "id": job.id,
                "status": job.status,
                "stage": job.stage,
                "progress": job.progress,
                "error": job.error,
                "duration": job.duration,
            })
            if job.status in TERMINAL:
                break
            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001 - never crash the server for one socket
        logger.exception("Render websocket failed")
    finally:
        db.close()
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass
