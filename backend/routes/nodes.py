from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.deps import node_key
from backend.errors import ApiError
from backend.models import Change, Conflict, Network, Node, SyncFile
from backend.routes.admin import conflict_out
from backend.schemas import ConflictOut, NodeChangeIn, NodeChangeOut, NodeConflictIn, NodeIn, NodeOut
from backend.utils import iso, latest_deletion_key

router = APIRouter(prefix="/networks/{network_id}", tags=["nodes"])


@router.put("/nodes/{node_id}", response_model=NodeOut)
def heartbeat(
    network_id: int,
    node_id: str,
    body: NodeIn,
    request: Request,
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> dict:
    if db.get(Network, network_id) is None:
        raise ApiError(404, "not_found", "network not found")
    row = db.scalar(select(Node).where(Node.network_id == network_id, Node.node_id == node_id))
    ip = body.ip or (request.client.host if request.client else "")
    now = datetime.now(timezone.utc)
    if row is None:
        row = Node(network_id=network_id, node_id=node_id, hostname=body.hostname, ip=ip, last_seen=now)
        db.add(row)
    else:
        row.hostname, row.ip, row.last_seen = body.hostname, ip, now
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row = db.scalar(select(Node).where(Node.network_id == network_id, Node.node_id == node_id))
        row.hostname, row.ip, row.last_seen = body.hostname, ip, now
        db.commit()
    return {"node_id": row.node_id, "hostname": row.hostname, "ip": row.ip, "last_seen": iso(row.last_seen)}


def change_out(c: Change) -> dict:
    timestamp = c.created_at
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return {
        "change_id": c.change_id,
        "path": c.path,
        "base_version": c.base_version,
        "new_version": c.new_version,
        "node_id": c.node_id,
        "hash": c.hash,
        "deleted": c.hash == "",
        "created_at": timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


@router.post("/changes", response_model=NodeChangeOut)
def report_change(
    network_id: int,
    body: NodeChangeIn,
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> dict:
    # Serialize changes to the file mirror with other reports and admin resolutions.
    if db.get(Network, network_id, with_for_update=True) is None:
        raise ApiError(404, "not_found", "network not found")
    existing = db.get(Change, body.change_id)
    if existing is not None:
        if existing.network_id != network_id:
            raise ApiError(400, "change_in_other_network", "change belongs to another network")
        return change_out(existing)
    change = Change(
        change_id=body.change_id,
        network_id=network_id,
        path=body.path,
        base_version=body.base_version,
        new_version=body.new_version,
        node_id=body.node_id,
        hash=body.hash,
    )
    current = db.scalar(select(SyncFile).where(SyncFile.network_id == network_id, SyncFile.path == body.path))
    current_key = (current.version, current.updated_by_node) if current else (0, "")
    deletion_key = latest_deletion_key(db, network_id, body.path)
    if current is not None and deletion_key >= current_key:
        # Correct a stale row that an older server may have restored after deletion.
        db.delete(current)
        db.flush()
        current = None
    if (body.new_version, body.node_id) > max(current_key, deletion_key):
        if body.hash == "":
            if current is not None:
                db.delete(current)
        elif current is None:
            db.add(SyncFile(
                network_id=network_id,
                path=body.path,
                version=body.new_version,
                hash=body.hash,
                updated_by_node=body.node_id,
            ))
        else:
            current.version = body.new_version
            current.hash = body.hash
            current.updated_by_node = body.node_id
    db.add(change)
    db.commit()
    db.refresh(change)
    return change_out(change)


@router.get("/changes", response_model=list[NodeChangeOut])
def list_changes(
    network_id: int,
    since: Optional[datetime] = Query(default=None),
    after_id: Optional[str] = Query(default=None, min_length=1, max_length=36),
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> list[dict]:
    if db.get(Network, network_id) is None:
        raise ApiError(404, "not_found", "network not found")
    query = select(Change).where(Change.network_id == network_id)
    if after_id is not None and since is None:
        raise ApiError(400, "validation_error", "after_id requires since")
    if since is not None:
        if since.tzinfo is None:
            since = since.replace(tzinfo=timezone.utc)
        since = since.astimezone(timezone.utc)
        if after_id is None:
            query = query.where(Change.created_at >= since)
        else:
            query = query.where(or_(
                Change.created_at > since,
                and_(Change.created_at == since, Change.change_id > after_id),
            ))
    rows = db.scalars(query.order_by(Change.created_at, Change.change_id).limit(500)).all()
    return [change_out(c) for c in rows]


@router.post("/conflicts", response_model=ConflictOut)
def report_conflict(
    network_id: int,
    body: NodeConflictIn,
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> dict:
    if db.get(Network, network_id) is None:
        raise ApiError(404, "not_found", "network not found")
    existing = db.scalar(
        select(Conflict).where(
            Conflict.network_id == network_id,
            Conflict.path == body.path,
            Conflict.main_hash == body.main_hash,
            Conflict.other_hash == body.other_hash,
            Conflict.status == "open",
        )
    )
    if existing is not None:
        return conflict_out(existing)
    row = Conflict(
        network_id=network_id,
        path=body.path,
        base_version=body.base_version,
        main_node_id=body.main_node_id,
        main_hash=body.main_hash,
        other_node_id=body.other_node_id,
        other_hash=body.other_hash,
        status="open",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return conflict_out(row)
