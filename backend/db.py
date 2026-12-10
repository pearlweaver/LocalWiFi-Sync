from typing import Iterator
from sqlalchemy import DDL, create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from backend.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"connect_timeout": 3})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    import backend.models

    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        columns = inspect(connection).get_columns("records")
        if not any(column["name"] == "description" for column in columns):
            # Upgrade Phase 1 databases. Existing records keep a null description.
            connection.execute(DDL("ALTER TABLE records ADD COLUMN IF NOT EXISTS description VARCHAR(1000)"))
