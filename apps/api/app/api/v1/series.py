from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.db.models import Episode, Project, Series, User
from app.db.session import get_db
from app.schemas.project import (
    EpisodeCreate,
    EpisodeOut,
    EpisodeUpdate,
    SeriesCreate,
    SeriesOut,
    SeriesUpdate,
)

router = APIRouter(prefix="/series", tags=["series"])
episodes_router = APIRouter(prefix="/episodes", tags=["episodes"])


@router.get("", response_model=list[SeriesOut])
def list_series(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Series).where(Series.user_id == user.id).order_by(Series.created_at.desc())).all()


@router.post("", response_model=SeriesOut, status_code=status.HTTP_201_CREATED)
def create_series(data: SeriesCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = Series(user_id=user.id, **data.model_dump())
    db.add(series)
    db.commit()
    db.refresh(series)
    return series


@router.get("/{series_id}", response_model=SeriesOut)
def get_series(series_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return owned(db, Series, series_id, user)


@router.patch("/{series_id}", response_model=SeriesOut)
def update_series(series_id: str, data: SeriesUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = owned(db, Series, series_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(series, key, value)
    db.commit()
    db.refresh(series)
    return series


@router.delete("/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_series(series_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = owned(db, Series, series_id, user)
    db.query(Episode).filter(Episode.series_id == series.id).delete()
    db.delete(series)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{series_id}/episodes", response_model=list[EpisodeOut])
def list_episodes(series_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = owned(db, Series, series_id, user)
    return db.scalars(select(Episode).where(Episode.series_id == series.id).order_by(Episode.number)).all()


@router.post("/{series_id}/episodes", response_model=EpisodeOut, status_code=status.HTTP_201_CREATED)
def create_episode(series_id: str, data: EpisodeCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = owned(db, Series, series_id, user)
    ep = Episode(series_id=series.id, title=data.title, number=data.number, summary=data.summary)
    db.add(ep)
    db.commit()
    db.refresh(ep)
    return ep


@episodes_router.get("/{episode_id}", response_model=EpisodeOut)
def get_episode(episode_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ep = db.get(Episode, episode_id)
    if ep is None:
        raise HTTPException(404, "Episode not found")
    series = db.get(Series, ep.series_id)
    if series is None or series.user_id != user.id:
        raise HTTPException(404, "Episode not found")
    return ep


@episodes_router.patch("/{episode_id}", response_model=EpisodeOut)
def update_episode(episode_id: str, data: EpisodeUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ep = get_episode(episode_id, user, db)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(ep, key, value)
    if data.project_id:
        project = db.get(Project, data.project_id)
        if project is None or project.user_id != user.id:
            raise HTTPException(404, "Project not found")
        project.series_id = ep.series_id
    db.commit()
    db.refresh(ep)
    return ep


@episodes_router.delete("/{episode_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_episode(episode_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ep = get_episode(episode_id, user, db)
    db.delete(ep)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
