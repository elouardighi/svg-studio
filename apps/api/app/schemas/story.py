from datetime import datetime

from pydantic import BaseModel, Field, field_validator

SCENE_TYPES = [
    "title", "text_card", "quote", "bullet_list", "timeline", "chart", "comparison",
    "diagram", "checklist", "icon_grid", "outro", "character_story", "dialogue",
    "chat", "cinematic", "memory", "location", "product", "data_viz",
]


class CharacterRef(BaseModel):
    name: str
    role: str = ""
    description: str = ""
    colors: dict = Field(default_factory=dict)


class ScenePlan(BaseModel):
    id: str
    type: str = "text_card"
    title: str = ""
    duration: float = Field(ge=0.5, le=120)
    narration: str = ""
    on_screen_text: str = ""
    mood: str = "calm"
    visual_description: str = ""
    animation: str = "fade_in"
    transition: str = "cut"
    data: dict = Field(default_factory=dict)  # template-specific payload

    @field_validator("type")
    @classmethod
    def _known_type(cls, v: str) -> str:
        return v if v in SCENE_TYPES else "text_card"


class StoryPlan(BaseModel):
    title: str
    type: str = "personal_story"
    duration: float = 60
    style: str = "dreamy"
    palette: dict = Field(default_factory=dict)
    characters: list[CharacterRef] = Field(default_factory=list)
    scenes: list[ScenePlan]

    @field_validator("scenes")
    @classmethod
    def _non_empty(cls, v: list[ScenePlan]) -> list[ScenePlan]:
        if not v:
            raise ValueError("Plan must contain at least one scene")
        return v


class BriefIn(BaseModel):
    brief: str = Field(min_length=3)
    story_type: str | None = None
    style: str | None = None
    duration: float | None = Field(default=None, ge=5, le=1200)
    aspect: str | None = None
    memory_ids: list[str] = Field(default_factory=list)
    character_ids: list[str] = Field(default_factory=list)
    series_id: str | None = None
    consent_cloud: bool = True


class GenerateStoryIn(BriefIn):
    project_id: str | None = None
    title: str | None = None
    create_project: bool = True
    replace_scenes: bool = True


class StoryResultOut(BaseModel):
    project_id: str
    plan: dict
    engine: str = "ai"  # ai | template
    provider: str = ""
    model: str = ""
    warnings: list[str] = Field(default_factory=list)


class PlanUpdate(BaseModel):
    plan: dict


class SceneRegenerateIn(BaseModel):
    instructions: str = ""
    keep_duration: bool = True


class ProjectChatIn(BaseModel):
    message: str


class ProjectChatOut(BaseModel):
    reply: str
    engine: str = "ai"
    actions: list[dict] = Field(default_factory=list)


class MemoryToScenesIn(BaseModel):
    memory_ids: list[str]
    project_id: str | None = None
    style: str = "nostalgic"
    consent_cloud: bool = False


class BackupOut(BaseModel):
    ok: bool
    path: str


class RestoreIn(BaseModel):
    bundle: dict


class RenderCreate(BaseModel):
    format: str = "mp4"  # mp4|webm|gif|png_sequence
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    include_narration: bool = True
    include_music: bool = True
    burn_subtitles: bool = False
    music_mood: str | None = None
    voice: str = ""


class RenderOut(BaseModel):
    id: str
    project_id: str
    status: str
    stage: str
    progress: float
    format: str
    width: int
    height: int
    fps: int
    duration: float
    output_path: str
    output_size: int
    error: str
    cancel_requested: bool
    created_at: datetime
    finished_at: datetime | None = None
    download_url: str = ""


class ExportOut(BaseModel):
    id: str
    render_job_id: str
    kind: str
    format: str
    status: str
    size_bytes: int
    download_url: str = ""
    created_at: datetime
