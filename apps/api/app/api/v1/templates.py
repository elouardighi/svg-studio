import shutil

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.models import User
from app.services.mcp.manager import MCP_AVAILABLE
from app.services.render.rasterizer import Rasterizer
from app.services.svg.templates import TEMPLATES
from app.services.svg.tokens import MOOD_ACCENTS, STYLES
from app.services.tts.service import list_voices
from app.services.story.engine import ASPECTS

router = APIRouter(prefix="/templates", tags=["templates"])

SCENE_LABELS = {
    "title": "Title card", "text_card": "Text card", "quote": "Quote", "bullet_list": "Bullet list",
    "timeline": "Timeline", "chart": "Chart", "comparison": "Comparison", "diagram": "Diagram",
    "checklist": "Checklist", "icon_grid": "Icon grid", "outro": "Outro", "character_story": "Character story",
    "dialogue": "Dialogue", "chat": "Chat", "cinematic": "Cinematic", "memory": "Memory",
    "location": "Location", "product": "Product", "data_viz": "Data visualization",
}


@router.get("/scenes")
def scene_types():
    return [
        {"type": t, "label": SCENE_LABELS.get(t, t.replace("_", " ").title())}
        for t in sorted(TEMPLATES.keys())
    ]


@router.get("/styles")
def styles():
    return STYLES


@router.get("/moods")
def moods():
    return sorted(MOOD_ACCENTS.keys())


@router.get("/aspects")
def aspects():
    return [{"aspect": k, "width": v[0], "height": v[1]} for k, v in ASPECTS.items()]


@router.get("/voices")
def voices():
    return list_voices()


@router.get("/capabilities")
def capabilities(user: User = Depends(get_current_user)):
    raster = Rasterizer().availability()
    return {
        "rasterizer": raster,
        "ffmpeg": bool(shutil.which(settings.ffmpeg_path)),
        "ffprobe": bool(shutil.which(settings.ffprobe_path)),
        "mcp": MCP_AVAILABLE,
        "tts": [v["provider"] for v in list_voices()],
        "render_formats": ["mp4", "webm", "gif", "png_sequence"],
        "max_upload_mb": settings.max_upload_mb,
    }
