from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    story_type: str = "personal_story"
    style: str = "dreamy"
    aspect: str = "16:9"
    width: int = 1920
    height: int = 1080
    fps: int = 30
    brief: str = ""
    series_id: str | None = None
    allow_cloud_ai: bool = True


class ProjectUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    story_type: str | None = None
    style: str | None = None
    aspect: str | None = None
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    status: str | None = None
    brief: str | None = None
    palette: dict | None = None
    allow_cloud_ai: bool | None = None


class ProjectOut(ORMModel):
    id: str
    title: str
    description: str
    story_type: str
    style: str
    aspect: str
    width: int
    height: int
    fps: int
    status: str
    brief: str
    palette: dict
    series_id: str | None
    allow_cloud_ai: bool
    created_at: datetime
    updated_at: datetime


class ProjectDetail(ProjectOut):
    plan: dict
    script: dict
    scene_count: int = 0
    total_duration: float = 0.0


class SeriesCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    palette: dict = Field(default_factory=dict)
    visual_identity: dict = Field(default_factory=dict)
    music_identity: dict = Field(default_factory=dict)
    continuity_rules: dict = Field(default_factory=dict)


class SeriesUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    palette: dict | None = None
    visual_identity: dict | None = None
    music_identity: dict | None = None
    continuity_rules: dict | None = None
    summary: str | None = None


class SeriesOut(ORMModel):
    id: str
    title: str
    description: str
    palette: dict
    visual_identity: dict
    music_identity: dict
    continuity_rules: dict
    summary: str
    created_at: datetime


class EpisodeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    number: int = 1
    summary: str = ""


class EpisodeUpdate(BaseModel):
    title: str | None = None
    number: int | None = None
    summary: str | None = None
    status: str | None = None
    project_id: str | None = None


class EpisodeOut(ORMModel):
    id: str
    series_id: str
    project_id: str | None
    title: str
    number: int
    summary: str
    status: str
    created_at: datetime
