from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_DIR / ".env", extra="ignore")

    app_name: str = "SVG Studio"
    app_env: str = "development"
    secret_key: str = "dev-only-secret-change-me-in-production-0000"
    database_url: str = "sqlite:///./storage/svgstudio.db"
    storage_dir: str = "./storage"
    public_base_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000"

    redis_url: str | None = None
    job_runner: str = "inline"

    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    resvg_helper_path: str = "../../packages/renderer/rasterize.mjs"
    render_fps: int = 30
    render_concurrency: int = 2

    allow_private_provider_urls: bool = True
    ai_request_timeout: int = 120
    ai_max_retries: int = 2

    edge_tts_voice: str = "en-US-AriaNeural"
    tts_provider: str = "edge"
    piper_path: str = ""
    piper_model: str = ""

    storage_backend: str = "local"  # local | s3
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "auto"

    access_token_expire_minutes: int = 1440
    max_upload_mb: int = 50
    rate_limit_per_minute: int = 120
    mcp_filesystem_roots: str = "./storage/mcp"

    # Resolved helpers
    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        if not p.is_absolute():
            p = (API_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def resvg_helper(self) -> Path:
        p = Path(self.resvg_helper_path)
        if not p.is_absolute():
            p = (API_DIR / p).resolve()
        return p

    @property
    def mcp_roots_path(self) -> Path:
        p = Path(self.mcp_filesystem_roots)
        if not p.is_absolute():
            p = (API_DIR / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite:///./"):
            rel = url.removeprefix("sqlite:///./")
            abs_path = (API_DIR / rel).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
