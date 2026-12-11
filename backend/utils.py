from datetime import datetime, timezone
from typing import Optional
from backend.models import Membership, Record, User
from backend.security import decrypt_text


def iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def folder_name(path: str) -> str:
    cleaned = path.strip().replace("\\", "/").rstrip("/")
    return cleaned.rsplit("/", 1)[-1]


def user_out(user: User, memberships: Optional[list[Membership]] = None) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "created_at": iso(user.created_at),
        "memberships": [{"network_id": m.network_id, "role": m.role} for m in memberships or []],
    }


def record_out(rec: Record) -> dict:
    phone: Optional[str] = decrypt_text(rec.phone_encrypted) if rec.phone_encrypted else None
    return {"id": rec.id, "title": rec.title, "phone": phone, "created_at": iso(rec.created_at)}
