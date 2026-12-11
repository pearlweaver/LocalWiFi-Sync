from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.config import COOKIE_NAME, COOKIE_SECURE, JWT_EXPIRE_MINUTES
from backend.db import get_db
from backend.deps import current_user
from backend.errors import ApiError
from backend.models import Membership, User
from backend.schemas import ChangePasswordIn, LoginIn, MessageOut, RegisterIn, UserOut
from backend.security import DUMMY_HASH, create_token, encrypt_text, hash_password, verify_password
from backend.utils import user_out

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> dict:
    if db.scalar(select(User.id).where(User.email == body.email)) is not None:
        raise ApiError(400, "email_taken", "email is already registered")
    phone = encrypt_text(body.phone) if body.phone else None
    user = User(name=body.name, email=body.email, password_hash=hash_password(body.password), phone_encrypted=phone)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(400, "email_taken", "email is already registered")
    db.refresh(user)
    return user_out(user)


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.email == body.email))
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not ok:
        raise ApiError(401, "invalid_credentials", "invalid email or password")
    response.set_cookie(
        COOKIE_NAME,
        create_token(user.id),
        max_age=JWT_EXPIRE_MINUTES * 60,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
    )
    return user_out(user, memberships_of(db, user.id))


@router.post("/logout", response_model=MessageOut)
def logout(response: Response, user: User = Depends(current_user)) -> dict:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=COOKIE_SECURE, samesite="strict")
    return {"message": "logged out"}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return user_out(user, memberships_of(db, user.id))


def memberships_of(db: Session, user_id: int) -> list[Membership]:
    return list(db.scalars(select(Membership).where(Membership.user_id == user_id).order_by(Membership.network_id)))


@router.post("/change-password", response_model=MessageOut)
def change_password(body: ChangePasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    if not verify_password(body.current_password, user.password_hash):
        raise ApiError(401, "invalid_credentials", "current password is wrong")
    user.password_hash = hash_password(body.new_password)
    db.add(user)
    db.commit()
    return {"message": "password changed"}
