from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.deps import node_key
from backend.errors import ApiError
from backend.models import Network, Node
from backend.schemas import NodeIn, NodeOut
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
    db.commit()
    return {"node_id": row.node_id, "hostname": row.hostname, "ip": row.ip, "last_seen": iso(row.last_seen)}
