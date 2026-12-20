"""Anthropic Messages API adapter."""
from __future__ import annotations

from collections.abc import Iterator

import httpx

from app.services.ai.base import (
    AIProviderError,
    ChatMessage,
    ChatParams,
    ChatResult,
    ModelInfo,
    estimate_tokens,
)

ANTHROPIC_VERSION = "2023-06-01"


class AnthropicAdapter:
    kind = "anthropic"

    def __init__(self, provider_name: str, base_url: str, api_key: str = "", headers: dict | None = None, timeout: float = 120):
        self.provider_name = provider_name
        base = base_url.rstrip("/")
        if base.endswith("/v1"):
            base = base[:-3]
        self.base_url = base or "https://api.anthropic.com"
        self.api_key = api_key
        self.headers = headers or {}
        self.timeout = timeout

    def _client(self, timeout: float | None = None) -> httpx.Client:
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            **self.headers,
        }
        return httpx.Client(timeout=timeout or self.timeout, headers=headers)

    def list_models(self) -> list[ModelInfo]:
        try:
            with self._client(15) as client:
                res = client.get(f"{self.base_url}/v1/models")
                res.raise_for_status()
                data = res.json()
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Model discovery failed: {exc}", provider=self.provider_name) from exc
        return [
            ModelInfo(id=item["id"], context_window=item.get("context_window"))
            for item in data.get("data", [])
            if item.get("id")
        ]

    def _payload(self, messages: list[ChatMessage], model: str, params: ChatParams) -> dict:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        convo = [m for m in messages if m.role != "system"]
        merged: list[dict] = []
        for m in convo:
            role = "assistant" if m.role == "assistant" else "user"
            if merged and merged[-1]["role"] == role:
                merged[-1]["content"] += "\n\n" + m.content
            else:
                merged.append({"role": role, "content": m.content})
        if not merged:
            merged = [{"role": "user", "content": "Continue."}]
        payload: dict = {
            "model": model,
            "max_tokens": params.max_tokens or 4096,
            "messages": merged,
            "temperature": params.temperature,
        }
        if system:
            payload["system"] = system
        return payload

    def chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> ChatResult:
        try:
            with self._client(params.timeout) as client:
                res = client.post(f"{self.base_url}/v1/messages", json=self._payload(messages, model, params))
                if res.status_code >= 400:
                    raise AIProviderError(
                        f"{self.provider_name}: HTTP {res.status_code}: {res.text[:400]}",
                        status_code=res.status_code,
                        provider=self.provider_name,
                    )
                data = res.json()
        except httpx.HTTPError as exc:
            raise AIProviderError(f"{self.provider_name}: {exc}", provider=self.provider_name) from exc
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        usage = data.get("usage") or {}
        return ChatResult(
            text=text,
            provider=self.provider_name,
            model=data.get("model") or model,
            prompt_tokens=usage.get("input_tokens") or estimate_tokens("".join(m.content for m in messages)),
            completion_tokens=usage.get("output_tokens") or estimate_tokens(text),
            finish_reason=data.get("stop_reason") or "stop",
            usage_estimated=not bool(usage),
        )

    def stream_chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> Iterator[str]:
        # Streaming is optional per provider; the manager falls back to chat().
        raise AIProviderError("Streaming not implemented for this provider", provider=self.provider_name)
