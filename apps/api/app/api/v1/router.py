from app.api.v1 import (
    account,
    assets,
    auth,
    characters,
    files,
    mcp,
    memories,
    projects,
    providers,
    renders,
    scenes,
    series,
    templates,
    ws,
)
from fastapi import APIRouter

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(account.router)
api_router.include_router(projects.router)
api_router.include_router(scenes.router)
api_router.include_router(series.router)
api_router.include_router(series.episodes_router)
api_router.include_router(characters.router)
api_router.include_router(memories.router)
api_router.include_router(assets.router)
api_router.include_router(assets.brand_router)
api_router.include_router(providers.router)
api_router.include_router(providers.ai_router)
api_router.include_router(mcp.router)
api_router.include_router(renders.router)
api_router.include_router(templates.router)
api_router.include_router(files.router)
api_router.include_router(ws.router)
