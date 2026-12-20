"""Provider presets shown in the UI. Nothing here is hardcoded into the manager:
presets only pre-fill the same provider form the user can edit freely."""
from app.schemas.ai import ProviderPreset

PRESETS: list[ProviderPreset] = [
    ProviderPreset(id="openai", name="OpenAI", kind="openai_compatible", base_url="https://api.openai.com/v1", is_local=False, needs_key=True, docs_url="https://platform.openai.com"),
    ProviderPreset(id="anthropic", name="Anthropic", kind="anthropic", base_url="https://api.anthropic.com", is_local=False, needs_key=True, docs_url="https://docs.anthropic.com"),
    ProviderPreset(id="gemini", name="Google Gemini", kind="gemini", base_url="https://generativelanguage.googleapis.com", is_local=False, needs_key=True, docs_url="https://ai.google.dev"),
    ProviderPreset(id="openrouter", name="OpenRouter", kind="openai_compatible", base_url="https://openrouter.ai/api/v1", is_local=False, needs_key=True, docs_url="https://openrouter.ai"),
    ProviderPreset(id="deepseek", name="DeepSeek", kind="openai_compatible", base_url="https://api.deepseek.com/v1", is_local=False, needs_key=True),
    ProviderPreset(id="groq", name="Groq", kind="openai_compatible", base_url="https://api.groq.com/openai/v1", is_local=False, needs_key=True),
    ProviderPreset(id="mistral", name="Mistral", kind="openai_compatible", base_url="https://api.mistral.ai/v1", is_local=False, needs_key=True),
    ProviderPreset(id="xai", name="xAI", kind="openai_compatible", base_url="https://api.x.ai/v1", is_local=False, needs_key=True),
    ProviderPreset(id="together", name="Together AI", kind="openai_compatible", base_url="https://api.together.xyz/v1", is_local=False, needs_key=True),
    ProviderPreset(id="fireworks", name="Fireworks AI", kind="openai_compatible", base_url="https://api.fireworks.ai/inference/v1", is_local=False, needs_key=True),
    ProviderPreset(id="ollama", name="Ollama (local)", kind="openai_compatible", base_url="http://localhost:11434/v1", is_local=True, needs_key=False),
    ProviderPreset(id="lmstudio", name="LM Studio (local)", kind="openai_compatible", base_url="http://localhost:1234/v1", is_local=True, needs_key=False),
    ProviderPreset(id="llamacpp", name="llama.cpp (local)", kind="openai_compatible", base_url="http://localhost:8080/v1", is_local=True, needs_key=False),
    ProviderPreset(id="localai", name="LocalAI (local)", kind="openai_compatible", base_url="http://localhost:8080/v1", is_local=True, needs_key=False),
    ProviderPreset(id="vllm", name="vLLM (local)", kind="openai_compatible", base_url="http://localhost:8000/v1", is_local=True, needs_key=False),
    ProviderPreset(id="custom", name="Custom OpenAI-compatible", kind="openai_compatible", base_url="", is_local=False, needs_key=False),
]
