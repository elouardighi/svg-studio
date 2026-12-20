from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.db.models import Memory, User
from app.db.session import get_db
from app.schemas.creative import MemoryCreate, MemoryOut, MemoryUpdate
from app.schemas.story import MemoryToScenesIn, StoryResultOut
from app.services.story.engine import generate_from_memories

router = APIRouter(prefix="/memories", tags=["memories"])


@router.get("", response_model=list[MemoryOut])
def list_memories(tag: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Memory).where(Memory.user_id == user.id).order_by(Memory.happened_on.desc().nullslast(), Memory.created_at.desc())
    memories = db.scalars(stmt).all()
    if tag:
        memories = [m for m in memories if tag in (m.tags or [])]
    return memories


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(data: MemoryCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memory = Memory(user_id=user.id, **data.model_dump())
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


@router.get("/{memory_id}", response_model=MemoryOut)
def get_memory(memory_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return owned(db, Memory, memory_id, user)


@router.patch("/{memory_id}", response_model=MemoryOut)
def update_memory(memory_id: str, data: MemoryUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memory = owned(db, Memory, memory_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(memory, key, value)
    db.commit()
    db.refresh(memory)
    return memory


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(memory_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memory = owned(db, Memory, memory_id, user)
    db.delete(memory)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/to-scenes", response_model=StoryResultOut)
def memories_to_scenes(data: MemoryToScenesIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not data.memory_ids:
        raise HTTPException(422, "Select at least one memory")
    project, result = generate_from_memories(db, user, data.memory_ids, data.project_id, data.style, data.consent_cloud)
    return StoryResultOut(project_id=project.id, plan=result.plan.model_dump(), engine=result.engine,
                          provider=result.provider, model=result.model, warnings=result.warnings)
