from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.deps import node_key
from backend.errors import ApiError
from backend.models import Change, Conflict, Network, Node, SyncFile
from backend.routes.admin import conflict_out
from backend.schemas import ConflictOut, NodeChangeIn, NodeChangeOut, NodeConflictIn, NodeIn, NodeOut
from backend.utils import iso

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
    return {
        "change_id": c.change_id,
        "path": c.path,
        "base_version": c.base_version,
        "new_version": c.new_version,
        "node_id": c.node_id,
        "hash": c.hash,
        "deleted": c.hash == "",
        "created_at": iso(c.created_at),
    }


@router.post("/changes", response_model=NodeChangeOut)
def report_change(
    network_id: int,
    body: NodeChangeIn,
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> dict:
    if db.get(Network, network_id) is None:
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
    db.add(change)
    if body.hash == "":
        db.execute(
            delete(SyncFile).where(
                SyncFile.network_id == network_id,
                SyncFile.path == body.path,
                SyncFile.version <= body.new_version,
            )
        )
    else:
        result = db.execute(
            update(SyncFile)
            .where(
                SyncFile.network_id == network_id,
                SyncFile.path == body.path,
                SyncFile.version < body.new_version,
            )
            .values(version=body.new_version, hash=body.hash, updated_by_node=body.node_id)
        )
        if result.rowcount == 0:
            exists = db.scalar(
                select(SyncFile.id).where(SyncFile.network_id == network_id, SyncFile.path == body.path)
            )
            if exists is None:
                try:
                    with db.begin_nested():
                        db.add(
                            SyncFile(
                                network_id=network_id,
                                path=body.path,
                                version=body.new_version,
                                hash=body.hash,
                                updated_by_node=body.node_id,
                            )
                        )
                except IntegrityError:
                    pass
    db.commit()
    db.refresh(change)
    return change_out(change)


@router.get("/changes", response_model=list[NodeChangeOut])
def list_changes(
    network_id: int,
    since: Optional[datetime] = Query(default=None),
    _: None = Depends(node_key),
    db: Session = Depends(get_db),
) -> list[dict]:
    if db.get(Network, network_id) is None:
        raise ApiError(404, "not_found", "network not found")
    query = select(Change).where(Change.network_id == network_id)
    if since is not None:
        query = query.where(Change.created_at >= since)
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
