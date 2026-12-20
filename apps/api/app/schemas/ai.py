from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = "openai_compatible"  # openai_compatible | anthropic | gemini
    base_url: str
    api_key: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    is_local: bool = False
    enabled: bool = True


class ProviderUpdate(BaseModel):
    name: str | None = None
    kind: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    headers: dict[str, str] | None = None
    is_local: bool | None = None
    enabled: bool | None = None


class ProviderOut(ORMModel):
    id: str
    name: str
    kind: str
    base_url: str
    is_local: bool
    enabled: bool
    has_api_key: bool = False
    api_key_hint: str = ""
    headers: dict
    last_status: dict
    created_at: datetime


class ProviderTestOut(BaseModel):
    ok: bool
    latency_ms: int = 0
    detail: str = ""
    models_found: int | None = None


class ModelOut(ORMModel):
    id: str
    provider_id: str
    model_name: str
    display_name: str
    capabilities: dict
    context_window: int | None
    max_output: int | None
    enabled: bool


class DiscoveredModel(BaseModel):
    id: str
    capabilities: dict = Field(default_factory=dict)
    context_window: int | None = None


class RouteUpsert(BaseModel):
    task: str
    provider_id: str | None = None
    model_name: str = ""
    params: dict = Field(default_factory=dict)
    fallback_provider_id: str | None = None
    fallback_model: str = ""


class RouteOut(ORMModel):
    id: str
    task: str
    provider_id: str | None
    model_name: str
    params: dict
    fallback_provider_id: str | None
    fallback_model: str


class GenerationOut(ORMModel):
    id: str
    task: str
    provider_name: str
    model: str
    status: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    error: str
    created_at: datetime


class UsageOut(ORMModel):
    day: date
    provider: str
    model: str
    task: str
    requests: int
    prompt_tokens: int
    completion_tokens: int
    cost_estimate: float


class ProviderPreset(BaseModel):
    id: str
    name: str
    kind: str
    base_url: str
    is_local: bool
    needs_key: bool
    docs_url: str = ""


class McpServerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    transport: str = "stdio"  # stdio | http
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    permissions: dict = Field(default_factory=dict)


class McpServerUpdate(BaseModel):
    name: str | None = None
    transport: str | None = None
    command: str | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    enabled: bool | None = None
    permissions: dict | None = None


class McpServerOut(ORMModel):
    id: str
    name: str
    transport: str
    command: str
    args: list
    url: str
    enabled: bool
    permissions: dict
    last_status: dict
    created_at: datetime


class McpToolOut(ORMModel):
    id: str
    server_id: str
    name: str
    description: str
    input_schema: dict
    enabled: bool
    requires_confirmation: bool


class McpToolToggle(BaseModel):
    enabled: bool | None = None
    requires_confirmation: bool | None = None


class McpToolCallIn(BaseModel):
    server_id: str
    tool_name: str
    arguments: dict = Field(default_factory=dict)
    confirmed: bool = False


class McpToolCallOut(BaseModel):
    ok: bool
    result: str = ""
    error: str = ""
    duration_ms: int = 0


class McpResourceOut(BaseModel):
    uri: str
    name: str
    description: str = ""
    mime_type: str = ""
