import os
from cryptography.fernet import Fernet

os.environ["DATABASE_URL"] = "postgresql+psycopg2://test:test@127.0.0.1:5432/test"
os.environ["JWT_SECRET"] = "t" * 40
os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
os.environ["SERVER_IP"] = "192.168.1.20"
os.environ["COOKIE_SECURE"] = "false"
os.environ["NODE_KEY"] = "test-node-key"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.models
from backend.db import Base, get_db
from backend.main import app

test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def override_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.create_all(test_engine)
    app.dependency_overrides[get_db] = override_db
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(test_engine)


@pytest.fixture
def db():
    session = TestSession()
    yield session
    session.close()


@pytest.fixture
def make_client():
    def build() -> TestClient:
        return TestClient(app, raise_server_exceptions=False)
    return build


PASSWORD = "correct-horse-12"


@pytest.fixture
def login(make_client):
    def do(email: str, phone: str | None = None, name: str = "Test User") -> TestClient:
        c = make_client()
        body = {"name": name, "email": email, "password": PASSWORD}
        if phone:
            body["phone"] = phone
        assert c.post("/api/v1/auth/register", json=body).status_code == 201
        assert c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
        return c
    return do
