import jwt
from typing import Optional
from fastapi import Cookie, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.errors import ApiError
from backend.models import Membership, User
from backend.security import read_token


def current_user(token: Optional[str] = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if not token:
        raise ApiError(401, "not_authenticated", "login required")
    try:
        user_id = read_token(token)
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "token_expired", "token expired")
    except jwt.PyJWTError:
        raise ApiError(401, "not_authenticated", "invalid token")
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(401, "not_authenticated", "invalid token")
    return user


def member_of(network_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Membership:
    row = db.scalar(select(Membership).where(Membership.network_id == network_id, Membership.user_id == user.id))
    if row is None:
        raise ApiError(403, "not_a_member", "not a member of this network")
    return row


def admin_of(row: Membership = Depends(member_of)) -> Membership:
    if row.role != "admin":
        raise ApiError(403, "admin_required", "admin role required")
    return row
