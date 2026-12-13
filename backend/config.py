import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def need(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"missing environment variable: {name}")
    return value


DATABASE_URL = need("DATABASE_URL")
JWT_SECRET = need("JWT_SECRET")
FERNET_KEY = need("FERNET_KEY")
SERVER_IP = need("SERVER_IP")
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").strip().lower() == "true"

if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters")

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 20
INVITE_EXPIRE_HOURS = 24
COOKIE_NAME = "token"
SERVER_NODE_ID = "server"
NODE_KEY = os.environ.get("NODE_KEY", "")
