from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, owned
from app.core.config import settings
from app.core.svg_sanitize import sanitize_svg
from app.db.models import Asset, BrandKit, Project, User
from app.db.session import get_db
from app.schemas.creative import AssetOut, BrandKitCreate, BrandKitOut
from app.services.storage.service import get_storage

router = APIRouter(prefix="/assets", tags=["assets"])

ALLOWED_MIME = {
    "image/png", "image/jpeg", "image/webp", "image/svg+xml", "image/gif",
    "audio/mpeg", "audio/wav", "audio/x-wav", "audio/ogg", "audio/mp4",
    "text/plain", "text/csv", "text/markdown", "application/json", "application/pdf",
    "font/ttf", "font/otf", "application/octet-stream",
}


@router.get("", response_model=list[AssetOut])
def list_assets(project_id: str | None = None, kind: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Asset).where(Asset.user_id == user.id).order_by(Asset.created_at.desc())
    if project_id:
        stmt = stmt.where(Asset.project_id == project_id)
    if kind:
        stmt = stmt.where(Asset.kind == kind)
    return db.scalars(stmt).all()


@router.post("/upload", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def upload_asset(
    file: UploadFile = File(...),
    project_id: str | None = Form(None),
    kind: str = Form("file"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if project_id:
        project = db.get(Project, project_id)
        if project is None or project.user_id != user.id:
            raise HTTPException(404, "Project not found")
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB limit")
    mime = file.content_type or "application/octet-stream"
    if mime not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported file type: {mime}")
    if mime == "image/svg+xml" or (file.filename or "").lower().endswith(".svg"):
        try:
            content = sanitize_svg(content.decode("utf-8", errors="replace")).encode()
        except ValueError as exc:
            raise HTTPException(422, f"Invalid SVG: {exc}")
        mime = "image/svg+xml"
    storage = get_storage()
    key = storage.new_key(f"assets/{user.id}", file.filename or "upload.bin")
    storage.save_bytes(key, content)
    asset = Asset(user_id=user.id, project_id=project_id, kind=kind, name=file.filename or "upload",
                  mime=mime, size_bytes=len(content), storage_key=key,
                  meta={"source": "upload"})
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return owned(db, Asset, asset_id, user)


@router.get("/{asset_id}/content")
def asset_content(asset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    asset = owned(db, Asset, asset_id, user)
    storage = get_storage()
    path = storage.local_path(asset.storage_key)
    if path is None:
        return RedirectResponse(storage.url(asset.storage_key))
    if not path.exists():
        raise HTTPException(404, "File missing from storage")
    return FileResponse(path, media_type=asset.mime, filename=asset.name)


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    asset = owned(db, Asset, asset_id, user)
    try:
        get_storage().delete(asset.storage_key)
    except Exception:  # noqa: BLE001 - DB row should still go
        pass
    db.delete(asset)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


brand_router = APIRouter(prefix="/brand-kits", tags=["brand-kits"])


@brand_router.get("", response_model=list[BrandKitOut])
def list_brand_kits(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(BrandKit).where(BrandKit.user_id == user.id)).all()


@brand_router.post("", response_model=BrandKitOut, status_code=status.HTTP_201_CREATED)
def create_brand_kit(data: BrandKitCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    kit = BrandKit(user_id=user.id, name=data.name, palette=data.palette, fonts=data.fonts)
    db.add(kit)
    db.commit()
    db.refresh(kit)
    return kit


@brand_router.delete("/{kit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_brand_kit(kit_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    kit = owned(db, BrandKit, kit_id, user)
    db.delete(kit)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
