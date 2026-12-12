from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased
from backend.activity import log_activity
from backend.db import get_db
from backend.deps import admin_of, current_user, member_of
from backend.errors import ApiError
from backend.models import Activity, Conflict, Invite, JoinRequest, Membership, Network, User
from backend.schemas import ActivityOut, DiscoverItem, JoinIn, JoinOut, JoinRequestIn, JoinRequestOut, MemberOut, MemberRemovedOut, NetworkDetailOut, NetworkIn, NetworkListItem, NetworkOut, NetworkUpdateIn
from backend.security import hash_token
from backend.utils import folder_name, iso

router = APIRouter(prefix="/networks", tags=["networks"])


@router.get("", response_model=list[NetworkListItem])
def list_networks(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    member_count = (
        select(func.count())
        .select_from(Membership)
        .where(Membership.network_id == Network.id)
        .correlate(Network)
        .scalar_subquery()
        .label("member_count")
    )
    open_conflicts = (
        select(func.count())
        .select_from(Conflict)
        .where(Conflict.network_id == Network.id, Conflict.status == "open")
        .correlate(Network)
        .scalar_subquery()
        .label("open_conflicts")
    )
    rows = db.execute(
        select(Network.id, Network.name, Network.description, Network.folder, Network.visible, Network.created_at, Membership.role, member_count, open_conflicts)
        .join(Membership, Membership.network_id == Network.id)
        .where(Membership.user_id == user.id)
        .order_by(Network.id)
    ).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "description": row.description,
            "folder": row.folder,
            "visible": row.visible,
            "role": row.role,
            "created_at": iso(row.created_at),
            "member_count": row.member_count,
            "open_conflicts": row.open_conflicts,
        }
        for row in rows
    ]


@router.get("/discover", response_model=list[DiscoverItem])
def discover(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    member_count = (
        select(func.count())
        .select_from(Membership)
        .where(Membership.network_id == Network.id)
        .correlate(Network)
        .scalar_subquery()
        .label("member_count")
    )
    requested = (
        select(func.count())
        .select_from(JoinRequest)
        .where(
            JoinRequest.network_id == Network.id,
            JoinRequest.user_id == user.id,
            JoinRequest.status == "pending",
        )
        .correlate(Network)
        .scalar_subquery()
        .label("requested")
    )
    rows = db.execute(
        select(Network.id, Network.name, Network.description, Network.folder, member_count, requested)
        .where(
            Network.visible.is_(True),
            ~select(Membership.network_id)
            .where(Membership.network_id == Network.id, Membership.user_id == user.id)
            .exists(),
        )
        .order_by(Network.id)
    ).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "description": row.description,
            "folder_name": folder_name(row.folder),
            "member_count": row.member_count,
            "requested": bool(row.requested),
        }
        for row in rows
    ]


def network_detail_payload(db: Session, net: Network, role: str) -> dict:
    member_count = db.scalar(select(func.count()).select_from(Membership).where(Membership.network_id == net.id))
    open_conflicts = db.scalar(
        select(func.count()).select_from(Conflict).where(Conflict.network_id == net.id, Conflict.status == "open")
    )
    return {
        "id": net.id,
        "name": net.name,
        "description": net.description,
        "folder": net.folder,
        "visible": net.visible,
        "role": role,
        "created_at": iso(net.created_at),
        "member_count": member_count,
        "open_conflicts": open_conflicts,
    }


@router.get("/{network_id}", response_model=NetworkDetailOut)
def get_network(network_id: int, row: Membership = Depends(member_of), db: Session = Depends(get_db)) -> dict:
    net = db.get(Network, network_id)
    return network_detail_payload(db, net, row.role)


@router.get("/{network_id}/members", response_model=list[MemberOut])
def list_members(network_id: int, row: Membership = Depends(member_of), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.network_id == network_id)
        .order_by(Membership.role, Membership.joined_at, Membership.user_id)
    ).all()
    return [
        {
            "user_id": m.user_id,
            "name": u.name,
            "role": m.role,
            "joined_at": iso(m.joined_at),
            "email": u.email if row.role == "admin" else None,
        }
        for m, u in rows
    ]


@router.delete("/{network_id}/members/{user_id}", response_model=MemberRemovedOut)
def remove_member(network_id: int, user_id: int, row: Membership = Depends(admin_of), db: Session = Depends(get_db)) -> dict:
    if user_id == row.user_id:
        raise ApiError(400, "cannot_remove_self", "admins cannot remove themselves")
    target = db.scalar(select(Membership).where(Membership.network_id == network_id, Membership.user_id == user_id))
    if target is None:
        raise ApiError(404, "not_found", "member not found")
    db.delete(target)
    log_activity(db, network_id, "member_removed", actor_user_id=row.user_id, subject_user_id=user_id)
    db.commit()
    return {"user_id": user_id, "removed": True}


@router.get("/{network_id}/activity", response_model=list[ActivityOut])
def list_activity(network_id: int, row: Membership = Depends(member_of), db: Session = Depends(get_db)) -> list[dict]:
    actor = aliased(User)
    subject = aliased(User)
    rows = db.execute(
        select(Activity, actor.name, subject.name)
        .outerjoin(actor, actor.id == Activity.actor_user_id)
        .outerjoin(subject, subject.id == Activity.subject_user_id)
        .where(Activity.network_id == network_id)
        .order_by(Activity.id.desc())
        .limit(50)
    ).all()
    return [
        {
            "id": a.id,
            "kind": a.kind,
            "actor_name": actor_name,
            "subject_name": subject_name,
            "detail": a.detail,
            "created_at": iso(a.created_at),
        }
        for a, actor_name, subject_name in rows
    ]


@router.post("/{network_id}/join-requests", response_model=JoinRequestOut)
def request_join(
    network_id: int,
    body: JoinRequestIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    net = db.get(Network, network_id)
    if net is None:
        raise ApiError(404, "not_found", "network not found")
    if db.scalar(select(Membership).where(Membership.network_id == network_id, Membership.user_id == user.id)) is not None:
        raise ApiError(400, "already_member", "already a member of this network")
    if not net.visible:
        raise ApiError(400, "network_not_visible", "this network only accepts invited members")
    row = db.scalar(select(JoinRequest).where(JoinRequest.network_id == network_id, JoinRequest.user_id == user.id))
    if row is not None and row.status == "pending":
        raise ApiError(400, "request_pending", "a join request is already pending")
    if folder_name(body.folder) != folder_name(net.folder):
        raise ApiError(400, "folder_mismatch", "folder name must match the network folder")
    if row is None:
        db.add(JoinRequest(network_id=network_id, user_id=user.id, folder=body.folder))
    else:
        row.folder = body.folder
        row.status = "pending"
        row.created_at = datetime.now(timezone.utc)
        row.decided_at = None
        row.decided_by = None
    log_activity(db, network_id, "join_requested", actor_user_id=user.id)
    db.commit()
    return {"network_id": network_id, "status": "pending"}


@router.post("", status_code=201, response_model=NetworkOut)
def create_network(body: NetworkIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    net = Network(name=body.name, description=body.description, folder=body.folder, visible=body.visible)
    db.add(net)
    db.flush()
    db.add(Membership(network_id=net.id, user_id=user.id, role="admin"))
    log_activity(db, net.id, "network_created", actor_user_id=user.id)
    db.commit()
    return {
        "id": net.id,
        "name": net.name,
        "description": net.description,
        "folder": net.folder,
        "visible": net.visible,
        "role": "admin",
    }


@router.post("/join", response_model=JoinOut)
def join_network(body: JoinIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    now = datetime.now(timezone.utc)
    invite = db.scalar(
        select(Invite).where(Invite.token_hash == hash_token(body.token), Invite.used_at.is_(None), Invite.expires_at > now)
    )
    if invite is None:
        raise ApiError(400, "invite_invalid", "invite token is invalid, expired, or already used")
    existing = db.scalar(select(Membership).where(Membership.network_id == invite.network_id, Membership.user_id == user.id))
    if existing is not None:
        raise ApiError(400, "already_member", "already a member of this network")
    net = db.get(Network, invite.network_id)
    if net is None or folder_name(body.folder) != folder_name(net.folder):
        raise ApiError(400, "folder_mismatch", "folder name must match the network folder")
    claim = db.execute(update(Invite).where(Invite.id == invite.id, Invite.used_at.is_(None)).values(used_at=now))
    if claim.rowcount != 1:
        db.rollback()
        raise ApiError(400, "invite_invalid", "invite token is invalid, expired, or already used")
    db.add(Membership(network_id=invite.network_id, user_id=user.id, role="user"))
    log_activity(db, invite.network_id, "member_joined", actor_user_id=user.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(400, "already_member", "already a member of this network")
    return {"network_id": invite.network_id, "role": "user"}


@router.patch("/{network_id}", response_model=NetworkDetailOut)
def update_network(
    network_id: int,
    body: NetworkUpdateIn,
    row: Membership = Depends(admin_of),
    db: Session = Depends(get_db),
) -> dict:
    fields = body.model_fields_set
    if not fields:
        raise ApiError(400, "nothing_to_update", "no fields to update")
    net = db.get(Network, network_id)
    for field in fields:
        setattr(net, field, getattr(body, field))
    log_activity(db, network_id, "network_updated", actor_user_id=row.user_id)
    db.commit()
    return network_detail_payload(db, net, row.role)
