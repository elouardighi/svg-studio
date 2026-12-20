"""Signed webhook delivery."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.crypto import decrypt_secret
from app.core.ssrf import UnsafeURLError, validate_outbound_url
from app.db.models import Webhook

logger = logging.getLogger(__name__)
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="webhook")


def _deliver(url: str, body: str, signature: str) -> None:
    try:
        with httpx.Client(timeout=15) as client:
            client.post(url, content=body, headers={
                "Content-Type": "application/json",
                "X-SVG-Event": json.loads(body).get("event", ""),
                "X-SVG-Signature": signature,
                "User-Agent": "SVG-Studio-Webhooks/1.0",
            })
    except Exception:  # noqa: BLE001 - delivery is best effort
        logger.warning("Webhook delivery failed for %s", url)


def dispatch_event(db: Session, user_id: str, event: str, payload: dict) -> int:
    hooks = db.scalars(
        select(Webhook).where(Webhook.user_id == user_id, Webhook.enabled.is_(True))
    ).all()
    delivered = 0
    for hook in hooks:
        if hook.events and event not in hook.events:
            continue
        try:
            validate_outbound_url(hook.url, allow_private=False)
        except UnsafeURLError as exc:
            logger.warning("Webhook URL rejected (%s): %s", hook.url, exc)
            continue
        secret = decrypt_secret(hook.secret_encrypted) if hook.secret_encrypted else ""
        body = json.dumps({"event": event, "data": payload, "timestamp": int(time.time())}, default=str)
        signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest() if secret else ""
        _pool.submit(_deliver, hook.url, body, signature)
        delivered += 1
    return delivered
