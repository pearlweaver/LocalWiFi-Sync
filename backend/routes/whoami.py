from fastapi import APIRouter, Request
from backend.config import SERVER_IP
from backend.schemas import WhoAmIOut

router = APIRouter(tags=["whoami"])


@router.get("/whoami", response_model=WhoAmIOut)
def whoami(request: Request) -> dict:
    client_ip = request.client.host if request.client else ""
    origin = "local" if client_ip in ("127.0.0.1", SERVER_IP) else "remote"
    return {"client_ip": client_ip, "server_ip": SERVER_IP, "origin": origin}
