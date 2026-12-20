"""Google Gemini (Generative Language API) adapter."""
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


class GeminiAdapter:
    kind = "gemini"

    def __init__(self, provider_name: str, base_url: str, api_key: str = "", headers: dict | None = None, timeout: float = 120):
        self.provider_name = provider_name
        base = base_url.rstrip("/")
        for suffix in ("/v1beta", "/v1"):
            if base.endswith(suffix):
                base = base[: -len(suffix)]
        self.base_url = base or "https://generativelanguage.googleapis.com"
        self.api_key = api_key
        self.headers = headers or {}
        self.timeout = timeout

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(timeout=timeout or self.timeout, headers={"Content-Type": "application/json", **self.headers})

    def list_models(self) -> list[ModelInfo]:
        try:
            with self._client(15) as client:
                res = client.get(f"{self.base_url}/v1beta/models", params={"key": self.api_key})
                res.raise_for_status()
                data = res.json()
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Model discovery failed: {exc}", provider=self.provider_name) from exc
        models = []
        for item in data.get("models", []):
            name = item.get("name", "").removeprefix("models/")
            if name:
                models.append(ModelInfo(id=name, context_window=item.get("inputTokenLimit")))
        return models

    def _payload(self, messages: list[ChatMessage], params: ChatParams) -> dict:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        contents = []
        for m in messages:
            if m.role == "system":
                continue
            contents.append({
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            })
        payload: dict = {
            "contents": contents or [{"role": "user", "parts": [{"text": "Continue."}]}],
            "generationConfig": {"temperature": params.temperature},
        }
        if params.max_tokens:
            payload["generationConfig"]["maxOutputTokens"] = params.max_tokens
        if params.json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        return payload

    def chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> ChatResult:
        try:
            with self._client(params.timeout) as client:
                res = client.post(
                    f"{self.base_url}/v1beta/models/{model}:generateContent",
                    params={"key": self.api_key},
                    json=self._payload(messages, params),
                )
                if res.status_code >= 400:
                    raise AIProviderError(
                        f"{self.provider_name}: HTTP {res.status_code}: {res.text[:400]}",
                        status_code=res.status_code,
                        provider=self.provider_name,
                    )
                data = res.json()
        except httpx.HTTPError as exc:
            raise AIProviderError(f"{self.provider_name}: {exc}", provider=self.provider_name) from exc
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError) as exc:
            raise AIProviderError(f"Unexpected Gemini response: {str(data)[:300]}", provider=self.provider_name) from exc
        usage = data.get("usageMetadata") or {}
        return ChatResult(
            text=text,
            provider=self.provider_name,
            model=model,
            prompt_tokens=usage.get("promptTokenCount") or estimate_tokens("".join(m.content for m in messages)),
            completion_tokens=usage.get("candidatesTokenCount") or estimate_tokens(text),
            finish_reason=(data["candidates"][0].get("finishReason") or "stop").lower(),
            usage_estimated=not bool(usage),
        )

    def stream_chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> Iterator[str]:
        raise AIProviderError("Streaming not implemented for this provider", provider=self.provider_name)
