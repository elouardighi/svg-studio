"""Test configuration.

Environment (database, storage) is redirected to a temp directory BEFORE importing
the app, because settings are cached at import time.
"""
import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="svgstudio-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_TMP / "storage")
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough"
os.environ["JOB_RUNNER"] = "inline"
os.environ["REDIS_URL"] = ""
os.environ["ALLOW_PRIVATE_PROVIDER_URLS"] = "true"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _init_db():
    """Ensure tables exist even when a test file runs without the TestClient lifespan."""
    from app.db.base import Base  # noqa: F401
    from app.db.session import engine
    import app.db.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def user_token(client):
    import uuid

    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    res = client.post("/api/v1/auth/register", json={"email": email, "password": "password123", "name": "Test User"})
    assert res.status_code == 201, res.text
    data = res.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
