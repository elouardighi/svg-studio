import hashlib
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.rate_limit import check_rate_limit
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.db.models  # noqa: F401 - register models with Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    Base.metadata.create_all(bind=engine)
    try:
        from app.services.jobs.runner import recover_interrupted_jobs

        db = SessionLocal()
        try:
            recover_interrupted_jobs(db)
        finally:
            db.close()
    except Exception:  # noqa: BLE001 - startup must not fail on recovery
        pass
    yield
    from app.services.jobs.runner import shutdown

    shutdown()


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        description="AI-powered animated SVG video creation platform. Every route is under /api/v1.",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        if request.method != "OPTIONS" and request.url.path.startswith("/api/v1") and not request.url.path.startswith("/api/v1/files"):
            auth = request.headers.get("Authorization") or request.headers.get("X-API-Key") or ""
            key = hashlib.sha256(auth.encode()).hexdigest()[:16] if auth else (request.client.host if request.client else "anon")
            allowed, remaining = check_rate_limit(key)
            if not allowed:
                return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"})
            response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response
        return await call_next(request)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/", tags=["system"])
    def root():
        return {"name": settings.app_name, "api": "/api/v1", "docs": "/docs"}

    @app.get("/health", tags=["system"])
    def health():
        return {"status": "ok", "env": settings.app_env}

    return app


app = create_app()
