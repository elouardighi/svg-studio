"""OpenAI-compatible adapter.

This one adapter covers OpenAI, OpenRouter, DeepSeek, Groq, Mistral, xAI, Together,
Fireworks, Ollama, LM Studio, llama.cpp, LocalAI, vLLM and any custom endpoint that
speaks the OpenAI chat-completions dialect.
"""
from __future__ import annotations

import json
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


class OpenAICompatibleAdapter:
    kind = "openai_compatible"

    def __init__(self, provider_name: str, base_url: str, api_key: str = "", headers: dict | None = None, timeout: float = 120):
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = headers or {}
        self.timeout = timeout

    def _client(self, timeout: float | None = None) -> httpx.Client:
        headers = {"Content-Type": "application/json", **self.headers}
        if self.api_key:
            headers.setdefault("Authorization", f"Bearer {self.api_key}")
        return httpx.Client(timeout=timeout or self.timeout, headers=headers)

    def list_models(self) -> list[ModelInfo]:
        try:
            with self._client(15) as client:
                res = client.get(f"{self.base_url}/models")
                res.raise_for_status()
                data = res.json()
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Model discovery failed: {exc}", provider=self.provider_name) from exc
        items = data.get("data") if isinstance(data, dict) else data
        models: list[ModelInfo] = []
        for item in items or []:
            if isinstance(item, str):
                models.append(ModelInfo(id=item))
            elif isinstance(item, dict) and item.get("id"):
                models.append(
                    ModelInfo(
                        id=item["id"],
                        context_window=item.get("context_length") or item.get("context_window"),
                    )
                )
        return sorted(models, key=lambda m: m.id)

    def chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> ChatResult:
        payload: dict = {
            "model": model,
            "messages": [m.as_dict() for m in messages],
            "temperature": params.temperature,
            "stream": False,
        }
        if params.max_tokens:
            payload["max_tokens"] = params.max_tokens
        if params.json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = dict(params.extra_headers)
        try:
            with self._client(params.timeout) as client:
                res = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
                if res.status_code == 400 and params.json_mode and "response_format" in res.text.lower():
                    # Model does not support JSON mode: retry without it.
                    payload.pop("response_format", None)
                    res = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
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
            choice = data["choices"][0]
            text = choice.get("message", {}).get("content") or ""
        except (KeyError, IndexError) as exc:
            raise AIProviderError(f"Unexpected response shape: {str(data)[:300]}", provider=self.provider_name) from exc
        usage = data.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens") or estimate_tokens("".join(m.content for m in messages))
        completion_tokens = usage.get("completion_tokens") or estimate_tokens(text)
        return ChatResult(
            text=text,
            provider=self.provider_name,
            model=data.get("model") or model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            finish_reason=choice.get("finish_reason") or "stop",
            usage_estimated=not bool(usage),
        )

    def stream_chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> Iterator[str]:
        payload = {
            "model": model,
            "messages": [m.as_dict() for m in messages],
            "temperature": params.temperature,
            "stream": True,
        }
        if params.max_tokens:
            payload["max_tokens"] = params.max_tokens
        try:
            with self._client(params.timeout) as client:
                with client.stream("POST", f"{self.base_url}/chat/completions", json=payload) as res:
                    if res.status_code >= 400:
                        body = res.read().decode(errors="replace")
                        raise AIProviderError(
                            f"{self.provider_name}: HTTP {res.status_code}: {body[:300]}",
                            status_code=res.status_code,
                            provider=self.provider_name,
                        )
                    for line in res.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            return
                        try:
                            chunk = json.loads(data)
                            delta = chunk["choices"][0].get("delta", {}).get("content")
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue
                        if delta:
                            yield delta
        except httpx.HTTPError as exc:
            raise AIProviderError(f"{self.provider_name}: {exc}", provider=self.provider_name) from exc
