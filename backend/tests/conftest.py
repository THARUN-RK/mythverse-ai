"""Pytest fixtures configuring an isolated PostgreSQL test database session."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Force isolated test configuration before importing app modules so host shell or root `.env` keys do not leak.
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://mythverse:mythverse_dev@localhost:5432/mythverse_test_db"
)
os.environ["JWT_SECRET_KEY"] = "test-only-jwt-secret-key-at-least-32-chars"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GCP_PROJECT_ID"] = ""
os.environ["GCS_MEDIA_BUCKET"] = ""
os.environ["CLOUD_RUN_WORKER_URL"] = ""
os.environ["YOUTUBE_CLIENT_ID"] = ""
os.environ["YOUTUBE_CLIENT_SECRET"] = ""

import app.models  # noqa: F401
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app

get_settings.cache_clear()
TEST_DATABASE_URL = os.environ["DATABASE_URL"]
test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create schema once on the dedicated PostgreSQL test database and drop at teardown."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def db_session() -> Session:
    """Provide a clean database state per test function."""
    for table in reversed(Base.metadata.sorted_tables):
        with test_engine.begin() as conn:
            conn.execute(table.delete())

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session):
    """FastAPI TestClient wired to the isolated PostgreSQL test session."""
    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
