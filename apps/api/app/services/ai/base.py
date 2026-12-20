"""AI provider abstractions shared by every adapter."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Literal, Protocol

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class ChatMessage:
    role: Role
    content: str

    def as_dict(self) -> dict:
        return {"role": self.role, "content": self.content}


@dataclass
class ChatParams:
    temperature: float = 0.7
    max_tokens: int | None = None
    context_size: int | None = None
    timeout: float | None = None
    stream: bool = False
    json_mode: bool = False
    extra_headers: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict | None) -> "ChatParams":
        data = data or {}
        allowed = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**allowed)


@dataclass
class ModelInfo:
    id: str
    capabilities: dict = field(default_factory=dict)
    context_window: int | None = None


@dataclass
class ChatResult:
    text: str
    provider: str = ""
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    finish_reason: str = "stop"
    usage_estimated: bool = False


class AIProviderError(Exception):
    def __init__(self, message: str, status_code: int | None = None, provider: str = ""):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.provider = provider


class AIAdapter(Protocol):
    provider_name: str
    kind: str

    def list_models(self) -> list[ModelInfo]: ...

    def chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> ChatResult: ...

    def stream_chat(self, messages: list[ChatMessage], model: str, params: ChatParams) -> Iterator[str]: ...


# --- Capability detection --------------------------------------------------

_VISION_HINTS = (
    "gpt-4o", "gpt-4.1", "gpt-5", "o3", "o4", "claude-3", "claude-4", "claude-sonnet",
    "claude-opus", "gemini", "llava", "vision", "qwen-vl", "qwen2.5-vl", "minicpm-v",
    "pixtral", "mistral-small", "molmo", "internvl",
)
_TOOL_HINTS = (
    "gpt-", "claude", "gemini", "qwen", "mistral", "llama-3", "llama3", "deepseek",
    "hermes", "command-r", "firefunction", "yi-",
)
_JSON_HINTS = _TOOL_HINTS + ("phi", "gemma")

_CONTEXT_HINTS: tuple[tuple[str, int], ...] = (
    ("gemini", 1_000_000),
    ("gpt-4.1", 1_000_000),
    ("gpt-4o", 128_000),
    ("gpt-5", 400_000),
    ("claude", 200_000),
    ("deepseek", 64_000),
    ("qwen", 32_768),
    ("mistral", 32_768),
    ("llama", 8_192),
    ("gemma", 8_192),
    ("phi", 4_096),
)


def infer_capabilities(model: str, kind: str = "openai_compatible") -> dict:
    """Best-effort capability detection; users can override in the UI."""
    m = model.lower()
    context = next((ctx for hint, ctx in _CONTEXT_HINTS if hint in m), 8192)
    return {
        "json_mode": any(h in m for h in _JSON_HINTS),
        "tool_calling": any(h in m for h in _TOOL_HINTS),
        "vision": any(h in m for h in _VISION_HINTS),
        "streaming": True,
        "max_context": context,
        "source": "heuristic",
    }


def estimate_tokens(text: str) -> int:
    """Cheap offline estimate (~4 chars per token). Used when providers omit usage."""
    return max(1, len(text) // 4) if text else 0
