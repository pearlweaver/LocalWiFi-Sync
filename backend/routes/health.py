import socket
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from backend.config import SERVER_IP
from backend.db import get_db
from backend.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
        up = True
    except SQLAlchemyError:
        up = False
    return {"hostname": socket.gethostname(), "ip": SERVER_IP, "database": up}
