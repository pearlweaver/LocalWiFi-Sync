from typing import Optional
from sqlalchemy.orm import Session
from backend.models import Activity


def log_activity(
    db: Session,
    network_id: int,
    kind: str,
    actor_user_id: Optional[int] = None,
    subject_user_id: Optional[int] = None,
    detail: Optional[str] = None,
) -> None:
    db.add(
        Activity(
            network_id=network_id,
            kind=kind,
            actor_user_id=actor_user_id,
            subject_user_id=subject_user_id,
            detail=detail,
        )
    )
