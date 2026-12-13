import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator
from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from backend.db import init_db
from backend.errors import install_handlers
from backend.routes import admin, auth, health, networks, nodes, records, whoami

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("backend")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        init_db()
    except SQLAlchemyError:
        log.error("database unreachable at startup; tables were not created")
    yield


app = FastAPI(
    title="LocalWiFi-Sync",
    lifespan=lifespan,
    # Keep standard Python logging and bypass the incompatible OpenTelemetry logger.
    telemetry={"logs": False},
)
install_handlers(app)

for module in (health, whoami, auth, networks, admin, nodes, records):
    app.include_router(module.router, prefix="/api/v1")
