import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
import jwt
from cryptography.fernet import Fernet
from backend.config import FERNET_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET

fernet = Fernet(FERNET_KEY.encode())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


DUMMY_HASH = hash_password("dummy-password-for-timing")


def encrypt_text(value: str) -> str:
    return fernet.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_text(value: str) -> str:
    return fernet.decrypt(value.encode("ascii")).decode("utf-8")


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES)}
    return jwt.encode(claims, JWT_SECRET, algorithm=JWT_ALGORITHM)


def read_token(token: str) -> Optional[int]:
    claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "sub"]})
    try:
        return int(claims["sub"])
    except (TypeError, ValueError):
        raise jwt.InvalidTokenError("bad subject")


def new_invite_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
