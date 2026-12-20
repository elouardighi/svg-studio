from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class SceneBase(BaseModel):
    type: str = "text_card"
    title: str = ""
    duration: float = Field(default=6.0, ge=0.5, le=600)
    narration: str = ""
    on_screen_text: str = ""
    mood: str = "calm"
    visual_description: str = ""


class SceneCreate(SceneBase):
    document: dict = Field(default_factory=dict)
    animation: dict = Field(default_factory=dict)
    transition: dict = Field(default_factory=dict)


class SceneUpdate(BaseModel):
    type: str | None = None
    title: str | None = None
    duration: float | None = Field(default=None, ge=0.5, le=600)
    narration: str | None = None
    on_screen_text: str | None = None
    mood: str | None = None
    visual_description: str | None = None
    document: dict | None = None
    animation: dict | None = None
    transition: dict | None = None
    status: str | None = None


class SceneOut(ORMModel):
    id: str
    project_id: str
    order_index: int
    type: str
    title: str
    duration: float
    narration: str
    on_screen_text: str
    mood: str
    visual_description: str
    document: dict
    animation: dict
    transition: dict
    status: str
    generation_meta: dict = {}
    updated_at: datetime


class SceneReorder(BaseModel):
    scene_ids: list[str]


class SceneSplit(BaseModel):
    at_time: float = Field(gt=0)


class CharacterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str = ""
    description: str = ""
    personality: str = ""
    series_id: str | None = None
    appearance: dict = Field(default_factory=dict)
    colors: dict = Field(default_factory=dict)
    voice: dict = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class CharacterUpdate(BaseModel):
    name: str | None = None
    role: str | None = None
    description: str | None = None
    personality: str | None = None
    appearance: dict | None = None
    colors: dict | None = None
    poses: dict | None = None
    expressions: dict | None = None
    voice: dict | None = None
    tags: list[str] | None = None


class CharacterOut(ORMModel):
    id: str
    name: str
    role: str
    description: str
    personality: str
    series_id: str | None
    appearance: dict
    colors: dict
    poses: dict
    expressions: dict
    voice: dict
    tags: list[str]
    created_at: datetime


class MemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    happened_on: str | None = None
    description: str = ""
    location: str = ""
    people: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    text: str = ""
    media: list[dict] = Field(default_factory=list)
    mood: str = "nostalgia"
    is_private: bool = True


class MemoryUpdate(BaseModel):
    title: str | None = None
    happened_on: str | None = None
    description: str | None = None
    location: str | None = None
    people: list[str] | None = None
    tags: list[str] | None = None
    text: str | None = None
    media: list[dict] | None = None
    mood: str | None = None
    is_private: bool | None = None


class MemoryOut(ORMModel):
    id: str
    title: str
    happened_on: str | None
    description: str
    location: str
    people: list
    tags: list
    text: str
    media: list
    mood: str
    is_private: bool
    created_at: datetime


class AssetOut(ORMModel):
    id: str
    kind: str
    name: str
    mime: str
    size_bytes: int
    project_id: str | None
    meta: dict
    created_at: datetime


class BrandKitCreate(BaseModel):
    name: str
    palette: dict = Field(default_factory=dict)
    fonts: dict = Field(default_factory=dict)


class BrandKitOut(ORMModel):
    id: str
    name: str
    palette: dict
    fonts: dict
    created_at: datetime
