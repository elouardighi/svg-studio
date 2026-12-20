"""Text-to-speech adapters.

Resolution order for a scene's narration:
1. The provider routed to the `narration` task (OpenAI-compatible /audio/speech,
   ElevenLabs, or any local speech server that speaks those APIs).
2. Edge TTS (free, no key, needs network + the `edge-tts` package).
3. Piper (local CLI, configured with PIPER_PATH).

If none is available the renderer continues without narration and reports it.
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.db.models import AiProvider, TaskRoute, User
from app.services.ai.manager import NoProviderConfigured, resolve_targets


class TTSUnavailable(Exception):
    pass


@dataclass
class TTSResult:
    path: str
    provider: str
    voice: str = ""
    duration: float = 0.0


def _narration_provider(db: Session, user_id: str) -> AiProvider | None:
    try:
        targets = resolve_targets(db, user_id, "narration")
        return targets[0].provider if targets else None
    except NoProviderConfigured:
        return None


def _openai_speech(provider: AiProvider, model: str, voice: str, text: str, out_path: Path) -> TTSResult:
    key = decrypt_secret(provider.api_key_encrypted) if provider.api_key_encrypted else ""
    base = provider.base_url.rstrip("/")
    headers = {"Content-Type": "application/json", **(provider.headers or {})}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    if "elevenlabs" in base:
        voice_id = voice or "21m00Tcm4TlvDq8ikWAM"
        url = f"{base}/v1/text-to-speech/{voice_id}"
        headers["xi-api-key"] = key
        payload = {"text": text, "model_id": model or "eleven_multilingual_v2"}
    else:
        url = f"{base}/audio/speech"
        payload = {"model": model or "tts-1", "voice": voice or "alloy", "input": text, "response_format": "mp3"}
    with httpx.Client(timeout=120) as client:
        res = client.post(url, headers=headers, json=payload)
        if res.status_code >= 400:
            raise TTSUnavailable(f"{provider.name}: HTTP {res.status_code}: {res.text[:200]}")
        out_path.write_bytes(res.content)
    return TTSResult(path=str(out_path), provider=provider.name, voice=voice)


def _edge_tts(text: str, voice: str, out_path: Path) -> TTSResult:
    try:
        import edge_tts  # optional dependency
    except ImportError as exc:
        raise TTSUnavailable("edge-tts is not installed") from exc

    async def run() -> None:
        communicate = edge_tts.Communicate(text, voice or settings.edge_tts_voice)
        await communicate.save(str(out_path))

    try:
        asyncio.run(run())
    except Exception as exc:  # network or service errors
        raise TTSUnavailable(f"Edge TTS failed: {exc}") from exc
    return TTSResult(path=str(out_path), provider="edge-tts", voice=voice or settings.edge_tts_voice)


def _piper(text: str, out_path: Path) -> TTSResult:
    piper = settings.piper_path or shutil.which("piper")
    if not piper or not settings.piper_model:
        raise TTSUnavailable("Piper is not configured (PIPER_PATH / PIPER_MODEL)")
    proc = subprocess.run(
        [piper, "--model", settings.piper_model, "--output_file", str(out_path)],
        input=text.encode(), capture_output=True, timeout=120,
    )
    if proc.returncode != 0:
        raise TTSUnavailable(f"Piper failed: {proc.stderr.decode(errors='replace')[:200]}")
    return TTSResult(path=str(out_path), provider="piper", voice="piper")


def synthesize(db: Session, user: User, text: str, out_path: Path, voice: str = "") -> TTSResult:
    text = (text or "").strip()
    if not text:
        raise TTSUnavailable("No narration text")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    provider = _narration_provider(db, user.id)
    if provider:
        route = db.query(TaskRoute).filter(TaskRoute.user_id == user.id, TaskRoute.task == "narration").first()
        model = route.model_name if route else ""
        try:
            return _openai_speech(provider, model, voice, text, out_path.with_suffix(".mp3"))
        except Exception as exc:  # noqa: BLE001 - try the next adapter
            errors.append(str(exc))
    try:
        return _edge_tts(text, voice, out_path.with_suffix(".mp3"))
    except TTSUnavailable as exc:
        errors.append(str(exc))
    try:
        return _piper(text, out_path.with_suffix(".wav"))
    except TTSUnavailable as exc:
        errors.append(str(exc))
    raise TTSUnavailable("No TTS available. " + " | ".join(errors[-3:]))


def list_voices() -> list[dict]:
    voices = [
        {"id": settings.edge_tts_voice, "name": "Aria (Edge)", "provider": "edge-tts"},
        {"id": "en-US-GuyNeural", "name": "Guy (Edge)", "provider": "edge-tts"},
        {"id": "alloy", "name": "Alloy (OpenAI)", "provider": "openai"},
        {"id": "nova", "name": "Nova (OpenAI)", "provider": "openai"},
        {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel (ElevenLabs)", "provider": "elevenlabs"},
        {"id": "piper", "name": "Piper (local)", "provider": "piper"},
    ]
    return voices
