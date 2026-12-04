import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.config import INVITE_EXPIRE_HOURS, SERVER_NODE_ID
from backend.db import get_db
from backend.deps import admin_of
from backend.errors import ApiError
from backend.models import Change, Conflict, Invite, Membership, SyncFile
from backend.schemas import ConflictOut, InviteOut, ResolveIn, ResolveOut
from backend.security import hash_token, new_invite_token
from backend.utils import iso

router = APIRouter(prefix="/networks/{network_id}/admin", tags=["admin"])


def conflict_out(c: Conflict) -> dict:
    return {
        "id": c.id,
        "file_path": c.path,
        "main": {"node_id": c.main_node_id, "hash": c.main_hash},
        "other": {"node_id": c.other_node_id, "hash": c.other_hash},
        "base_version": c.base_version,
        "created_at": iso(c.created_at),
    }


@router.post("/invites", status_code=201, response_model=InviteOut)
def create_invite(network_id: int, row: Membership = Depends(admin_of), db: Session = Depends(get_db)) -> dict:
    token = new_invite_token()
    expires = datetime.now(timezone.utc) + timedelta(hours=INVITE_EXPIRE_HOURS)
    db.add(Invite(network_id=network_id, token_hash=hash_token(token), created_by=row.user_id, expires_at=expires))
    db.commit()
    return {"token": token, "expires_at": iso(expires)}


@router.get("/conflicts", response_model=list[ConflictOut])
def list_conflicts(network_id: int, row: Membership = Depends(admin_of), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(
        select(Conflict).where(Conflict.network_id == network_id, Conflict.status == "open").order_by(Conflict.id)
    ).all()
    return [conflict_out(c) for c in rows]


@router.post("/conflicts/{conflict_id}/resolve", response_model=ResolveOut)
def resolve_conflict(
    network_id: int,
    conflict_id: int,
    body: ResolveIn,
    row: Membership = Depends(admin_of),
    db: Session = Depends(get_db),
) -> dict:
    if body.keep not in ("main", "other"):
        raise ApiError(400, "invalid_choice", "keep must be 'main' or 'other'")
    conflict = db.scalar(select(Conflict).where(Conflict.id == conflict_id, Conflict.network_id == network_id))
    if conflict is None:
        raise ApiError(404, "not_found", "conflict not found")
    if conflict.status != "open":
        raise ApiError(400, "already_resolved", "conflict is already resolved")
    chosen = conflict.main_hash if body.keep == "main" else conflict.other_hash
    current = db.scalar(select(SyncFile).where(SyncFile.network_id == network_id, SyncFile.path == conflict.path))
    if current is None:
        current = SyncFile(
            network_id=network_id, path=conflict.path, version=conflict.base_version + 1, hash=chosen, updated_by_node=SERVER_NODE_ID
        )
        db.add(current)
        old_version = conflict.base_version
    else:
        old_version = current.version
        current.version = old_version + 1
        current.hash = chosen
        current.updated_by_node = SERVER_NODE_ID
    db.add(
        Change(
            change_id=str(uuid.uuid4()),
            network_id=network_id,
            path=conflict.path,
            base_version=old_version,
            new_version=old_version + 1,
            node_id=SERVER_NODE_ID,
            hash=chosen,
        )
    )
    conflict.status = "resolved"
    db.commit()
    return {"id": conflict.id, "status": "resolved", "file_path": conflict.path, "new_version": old_version + 1}
