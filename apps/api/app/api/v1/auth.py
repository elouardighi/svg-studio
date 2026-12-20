from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import audit, client_ip, get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    email = data.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    count = db.query(User).count()
    user = User(
        email=email,
        password_hash=hash_password(data.password),
        name=data.name.strip(),
        role="owner" if count == 0 else "member",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit(db, user.id, "auth.register", user.email, ip=client_ip(request))
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower().strip()))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")
    from app.db.base import utcnow

    user.last_login_at = utcnow()
    db.commit()
    db.refresh(user)
    audit(db, user.id, "auth.login", user.email, ip=client_ip(request))
    return TokenOut(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(payload: dict, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if "name" in payload:
        user.name = str(payload["name"])[:120]
    db.commit()
    db.refresh(user)
    return user
