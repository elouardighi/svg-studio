from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IDMixin, TimestampMixin


class Project(Base, IDMixin, TimestampMixin):
    __tablename__ = "projects"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    series_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    story_type: Mapped[str] = mapped_column(String(50), default="personal_story")
    style: Mapped[str] = mapped_column(String(50), default="dreamy")
    aspect: Mapped[str] = mapped_column(String(12), default="16:9")
    width: Mapped[int] = mapped_column(Integer, default=1920)
    height: Mapped[int] = mapped_column(Integer, default=1080)
    fps: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    brief: Mapped[str] = mapped_column(Text, default="")
    plan: Mapped[dict] = mapped_column(JSON, default=dict)
    script: Mapped[dict] = mapped_column(JSON, default=dict)
    palette: Mapped[dict] = mapped_column(JSON, default=dict)
    brand_kit_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    allow_cloud_ai: Mapped[bool] = mapped_column(Boolean, default=True)


class Series(Base, IDMixin, TimestampMixin):
    __tablename__ = "series"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    visual_identity: Mapped[dict] = mapped_column(JSON, default=dict)
    palette: Mapped[dict] = mapped_column(JSON, default=dict)
    music_identity: Mapped[dict] = mapped_column(JSON, default=dict)
    continuity_rules: Mapped[dict] = mapped_column(JSON, default=dict)
    summary: Mapped[str] = mapped_column(Text, default="")


class Episode(Base, IDMixin, TimestampMixin):
    __tablename__ = "episodes"

    series_id: Mapped[str] = mapped_column(ForeignKey("series.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    number: Mapped[int] = mapped_column(Integer, default=1)
    summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="draft")


class Scene(Base, IDMixin, TimestampMixin):
    __tablename__ = "scenes"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String(50), default="text_card")
    title: Mapped[str] = mapped_column(String(255), default="")
    duration: Mapped[float] = mapped_column(Float, default=6.0)
    narration: Mapped[str] = mapped_column(Text, default="")
    on_screen_text: Mapped[str] = mapped_column(Text, default="")
    mood: Mapped[str] = mapped_column(String(50), default="calm")
    visual_description: Mapped[str] = mapped_column(Text, default="")
    document: Mapped[dict] = mapped_column(JSON, default=dict)   # layers, background, tokens
    animation: Mapped[dict] = mapped_column(JSON, default=dict)  # tracks
    transition: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(30), default="ready")
    generation_meta: Mapped[dict] = mapped_column(JSON, default=dict)


class Character(Base, IDMixin, TimestampMixin):
    __tablename__ = "characters"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    series_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    personality: Mapped[str] = mapped_column(Text, default="")
    appearance: Mapped[dict] = mapped_column(JSON, default=dict)
    colors: Mapped[dict] = mapped_column(JSON, default=dict)
    poses: Mapped[dict] = mapped_column(JSON, default=dict)
    expressions: Mapped[dict] = mapped_column(JSON, default=dict)
    voice: Mapped[dict] = mapped_column(JSON, default=dict)
    reference_svg: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)


class Memory(Base, IDMixin, TimestampMixin):
    __tablename__ = "memories"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    happened_on: Mapped[str | None] = mapped_column(String(30), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(255), default="")
    people: Mapped[list] = mapped_column(JSON, default=list)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    text: Mapped[str] = mapped_column(Text, default="")
    media: Mapped[list] = mapped_column(JSON, default=list)
    mood: Mapped[str] = mapped_column(String(50), default="nostalgia")
    is_private: Mapped[bool] = mapped_column(Boolean, default=True)


class Asset(Base, IDMixin, TimestampMixin):
    __tablename__ = "assets"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    kind: Mapped[str] = mapped_column(String(30), default="file")  # svg|audio|image|font|json|text|video
    name: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_key: Mapped[str] = mapped_column(String(500))
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class BrandKit(Base, IDMixin, TimestampMixin):
    __tablename__ = "brand_kits"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    palette: Mapped[dict] = mapped_column(JSON, default=dict)
    fonts: Mapped[dict] = mapped_column(JSON, default=dict)
    logo_asset_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
