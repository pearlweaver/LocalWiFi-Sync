from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.db import get_db
from backend.deps import current_user
from backend.errors import ApiError
from backend.models import Record, User
from backend.schemas import MessageOut, RecordIn, RecordOut
from backend.security import encrypt_text
from backend.utils import record_out

router = APIRouter(prefix="/records", tags=["records"])


def own_record(db: Session, user: User, rec_id: int) -> Record:
    rec = db.scalar(select(Record).where(Record.id == rec_id, Record.user_id == user.id))
    if rec is None:
        raise ApiError(404, "not_found", "record not found")
    return rec


@router.post("", status_code=201, response_model=RecordOut)
def create_record(body: RecordIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    phone = encrypt_text(body.phone) if body.phone else None
    rec = Record(user_id=user.id, title=body.title, phone_encrypted=phone, description=body.description)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return record_out(rec)


@router.get("", response_model=list[RecordOut])
def list_records(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Record).where(Record.user_id == user.id).order_by(Record.id)).all()
    return [record_out(r) for r in rows]


@router.get("/{rec_id}", response_model=RecordOut)
def get_record(rec_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return record_out(own_record(db, user, rec_id))


@router.put("/{rec_id}", response_model=RecordOut)
def update_record(rec_id: int, body: RecordIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rec = own_record(db, user, rec_id)
    rec.title = body.title
    rec.phone_encrypted = encrypt_text(body.phone) if body.phone else None
    rec.description = body.description
    db.commit()
    return record_out(rec)


@router.delete("/{rec_id}", response_model=MessageOut)
def delete_record(rec_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rec = own_record(db, user, rec_id)
    db.delete(rec)
    db.commit()
    return {"message": "record deleted"}
