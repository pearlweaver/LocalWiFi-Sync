import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.activity import log_activity
from backend.config import INVITE_EXPIRE_HOURS, SERVER_NODE_ID
from backend.db import get_db
from backend.deps import admin_of
from backend.errors import ApiError
from backend.models import Change, Conflict, Invite, JoinRequest, Membership, Network, SyncFile, User
from backend.schemas import (
    AdminRequestOut,
    ConflictOut,
    InviteOut,
    RequestDecisionIn,
    RequestDecisionOut,
    ResolveIn,
    ResolveOut,
)
from backend.security import hash_token, new_invite_token
from backend.utils import iso, latest_deletion_key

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


@router.get("/requests", response_model=list[AdminRequestOut])
def list_requests(network_id: int, row: Membership = Depends(admin_of), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(JoinRequest, User)
        .join(User, User.id == JoinRequest.user_id)
        .where(JoinRequest.network_id == network_id, JoinRequest.status == "pending")
        .order_by(JoinRequest.created_at, JoinRequest.id)
    ).all()
    return [
        {
            "id": req.id,
            "user_id": req.user_id,
            "user_name": user.name,
            "user_email": user.email,
            "folder": req.folder,
            "created_at": iso(req.created_at),
        }
        for req, user in rows
    ]


def apply_decision(db: Session, network_id: int, request_id: int, approve: bool, admin_id: int) -> JoinRequest:
    req = db.scalar(select(JoinRequest).where(JoinRequest.id == request_id, JoinRequest.network_id == network_id))
    if req is None:
        raise ApiError(404, "not_found", "join request not found")
    claim = db.execute(
        update(JoinRequest)
        .where(JoinRequest.id == request_id, JoinRequest.network_id == network_id, JoinRequest.status == "pending")
        .values(
            status="approved" if approve else "denied",
            decided_at=datetime.now(timezone.utc),
            decided_by=admin_id,
        )
    )
    if claim.rowcount != 1:
        db.rollback()
        raise ApiError(400, "already_decided", "join request was already decided")
    log_activity(
        db,
        network_id,
        "request_approved" if approve else "request_denied",
        actor_user_id=admin_id,
        subject_user_id=req.user_id,
    )
    if approve:
        exists = db.scalar(select(Membership).where(Membership.network_id == network_id, Membership.user_id == req.user_id))
        if exists is None:
            try:
                with db.begin_nested():
                    db.add(Membership(network_id=network_id, user_id=req.user_id, role="user"))
                log_activity(db, network_id, "member_joined", actor_user_id=req.user_id)
            except IntegrityError:
                pass
    db.commit()
    db.refresh(req)
    return req


@router.post("/requests/{request_id}", response_model=RequestDecisionOut)
def decide_request(
    network_id: int,
    request_id: int,
    body: RequestDecisionIn,
    row: Membership = Depends(admin_of),
    db: Session = Depends(get_db),
) -> dict:
    req = apply_decision(db, network_id, request_id, body.approve, row.user_id)
    return {"id": req.id, "status": req.status}


@router.post("/invites", status_code=201, response_model=InviteOut)
def create_invite(network_id: int, row: Membership = Depends(admin_of), db: Session = Depends(get_db)) -> dict:
    token = new_invite_token()
    expires = datetime.now(timezone.utc) + timedelta(hours=INVITE_EXPIRE_HOURS)
    db.add(Invite(network_id=network_id, token_hash=hash_token(token), created_by=row.user_id, expires_at=expires))
    log_activity(db, network_id, "invite_created", actor_user_id=row.user_id)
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
    if db.get(Network, network_id, with_for_update=True) is None:
        raise ApiError(404, "not_found", "network not found")
    conflict = db.scalar(select(Conflict).where(Conflict.id == conflict_id, Conflict.network_id == network_id))
    if conflict is None:
        raise ApiError(404, "not_found", "conflict not found")
    if conflict.status != "open":
        raise ApiError(400, "already_resolved", "conflict is already resolved")
    chosen = conflict.main_hash if body.keep == "main" else conflict.other_hash
    current = db.scalar(select(SyncFile).where(SyncFile.network_id == network_id, SyncFile.path == conflict.path))
    deletion_version, _ = latest_deletion_key(db, network_id, conflict.path)
    old_version = max(conflict.base_version, current.version if current else 0, deletion_version)
    if current is None:
        current = SyncFile(
            network_id=network_id, path=conflict.path, version=old_version + 1, hash=chosen, updated_by_node=SERVER_NODE_ID
        )
        db.add(current)
    else:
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
    log_activity(db, network_id, "conflict_resolved", actor_user_id=row.user_id, detail=conflict.path)
    db.commit()
    return {"id": conflict.id, "status": "resolved", "file_path": conflict.path, "new_version": old_version + 1}
