from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from backend.models import Change, Membership, Record, User
from backend.security import decrypt_text


def iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_deletion_key(db: Session, network_id: int, path: str) -> tuple[int, str]:
    tombstones = (Change.network_id == network_id, Change.path == path, Change.hash == "")
    latest_version = select(func.max(Change.new_version)).where(*tombstones).scalar_subquery()
    rows = db.execute(
        select(Change.new_version, Change.node_id)
        .where(*tombstones, Change.new_version == latest_version)
    )
    # Use the same node ID ordering as the peer-to-peer reconciliation code.
    return max(((row.new_version, row.node_id) for row in rows), default=(0, ""))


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
    return {
        "id": rec.id,
        "title": rec.title,
        "phone": phone,
        "description": rec.description,
        "created_at": iso(rec.created_at),
    }
