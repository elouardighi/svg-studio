from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.core.errors import AppError
from app.db.models import Character, Series, User
from app.db.session import get_db
from app.schemas.creative import CharacterCreate, CharacterOut, CharacterUpdate
from app.services.ai.base import AIProviderError
from app.services.ai.manager import NoProviderConfigured, chat
from app.services.ai.base import ChatMessage
from app.services.characters.generator import (
    derive_appearance,
    derive_colors,
    derive_voice,
    generate_expressions,
    generate_poses,
    reference_svg,
)
from app.services.story.parser import JSONParseError, parse_json
from app.services.svg.components import character as character_svg
from app.services.svg.tokens import palette_for

router = APIRouter(prefix="/characters", tags=["characters"])


@router.get("", response_model=list[CharacterOut])
def list_characters(
    series_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Character).where(Character.user_id == user.id).order_by(Character.created_at)
    if series_id:
        stmt = stmt.where(Character.series_id == series_id)
    return db.scalars(stmt).all()


@router.post("", response_model=CharacterOut, status_code=status.HTTP_201_CREATED)
def create_character(data: CharacterCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.series_id:
        series = db.get(Series, data.series_id)
        if series is None or series.user_id != user.id:
            raise HTTPException(404, "Series not found")
    palette = palette_for("dreamy")
    appearance = {**derive_appearance(data.name), **(data.appearance or {})}
    colors = {**derive_colors(data.name, palette), **(data.colors or {})}
    char = Character(
        user_id=user.id, series_id=data.series_id, name=data.name, role=data.role,
        description=data.description, personality=data.personality, appearance=appearance,
        colors=colors, voice={**derive_voice(data.name), **(data.voice or {})}, tags=data.tags,
    )
    char.poses = generate_poses(char.name, appearance, colors)
    char.expressions = generate_expressions(char.name, appearance, colors)
    char.reference_svg = reference_svg(char.name, appearance, colors)
    db.add(char)
    db.commit()
    db.refresh(char)
    return char


@router.get("/{character_id}", response_model=CharacterOut)
def get_character(character_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return owned(db, Character, character_id, user)


@router.patch("/{character_id}", response_model=CharacterOut)
def update_character(character_id: str, data: CharacterUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    char = owned(db, Character, character_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(char, key, value)
    if data.appearance is not None or data.colors is not None:
        char.poses = generate_poses(char.name, char.appearance, char.colors)
        char.expressions = generate_expressions(char.name, char.appearance, char.colors)
        char.reference_svg = reference_svg(char.name, char.appearance, char.colors)
    db.commit()
    db.refresh(char)
    return char


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_character(character_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    char = owned(db, Character, character_id, user)
    db.delete(char)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{character_id}/poses/regenerate", response_model=CharacterOut)
def regenerate_poses(character_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    char = owned(db, Character, character_id, user)
    char.poses = generate_poses(char.name, char.appearance, char.colors)
    char.expressions = generate_expressions(char.name, char.appearance, char.colors)
    char.reference_svg = reference_svg(char.name, char.appearance, char.colors)
    db.commit()
    db.refresh(char)
    return char


@router.get("/{character_id}/svg")
def character_svg_endpoint(
    character_id: str, pose: str = "standing", expression: str = "happy",
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    char = owned(db, Character, character_id, user)
    appearance = char.appearance or {}
    body = character_svg(
        x=100, y=390, scale=1.0, pose=pose, expression=expression, colors=char.colors or {},
        hair_style=appearance.get("hair_style", "short"), id_prefix="preview",
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="400" viewBox="0 0 200 400">{body}</svg>'
    return Response(content=svg, media_type="image/svg+xml")


@router.post("/{character_id}/ai-design", response_model=CharacterOut)
def ai_design(character_id: str, payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    char = owned(db, Character, character_id, user)
    hint = str(payload.get("hint") or char.description or "a friendly character")
    palette = {}
    if char.series_id:
        series = db.get(Series, char.series_id)
        palette = series.palette if series else {}
    try:
        msgs = [
            ChatMessage("system", "You design a recurring cartoon character. Return ONLY JSON with fields description, personality, appearance {hair_style, expression}, colors {skin, hair, shirt, pants, accent}, voice {style}."),
            ChatMessage("user", f"Name: {char.name}\nHint: {hint}\nRole: {char.role}\nPalette: {palette}"),
        ]
        result = chat(db, user.id, "character_design", msgs, json_mode=True)
        data = parse_json(result.text)
    except NoProviderConfigured:
        raise AppError(409, "Configure an AI provider to design characters automatically.", "no_provider")
    except (AIProviderError, JSONParseError) as exc:
        raise AppError(502, f"Character design failed: {str(exc)[:300]}", "provider_error")
    char.description = str(data.get("description") or char.description)[:1000]
    char.personality = str(data.get("personality") or char.personality)[:1000]
    char.appearance = {**(char.appearance or {}), **(data.get("appearance") or {})}
    char.colors = {**(char.colors or {}), **(data.get("colors") or {})}
    char.voice = {**(char.voice or {}), **(data.get("voice") or {})}
    char.poses = generate_poses(char.name, char.appearance, char.colors)
    char.expressions = generate_expressions(char.name, char.appearance, char.colors)
    char.reference_svg = reference_svg(char.name, char.appearance, char.colors)
    db.commit()
    db.refresh(char)
    return char
