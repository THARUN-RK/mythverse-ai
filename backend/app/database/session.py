"""Database engine, session factory, and health probe."""

import logging
import os
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _build_engine():
    settings = get_settings()
    is_serverless = bool(os.environ.get("VERCEL"))
    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {"echo": settings.db_echo}

    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif settings.database_url.startswith("postgresql"):
        connect_args["connect_timeout"] = 5

    if is_serverless:
        engine_kwargs["poolclass"] = NullPool
    else:
        engine_kwargs["pool_pre_ping"] = True

    return create_engine(
        settings.database_url,
        connect_args=connect_args,
        **engine_kwargs,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> tuple[bool, str | None]:
    """Verify live database connectivity using a lightweight SELECT 1 query."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except SQLAlchemyError as exc:
        target_host = engine.url.host or "unknown"
        if os.environ.get("VERCEL") and target_host in {"localhost", "127.0.0.1"}:
            logger.error(
                "Database connectivity check failed: %s (DATABASE_URL still points to %s on Vercel; "
                "set DATABASE_URL to a reachable PostgreSQL instance and run alembic upgrade head)",
                exc.__class__.__name__,
                target_host,
            )
        else:
            logger.error(
                "Database connectivity check failed: %s (host=%s)",
                exc.__class__.__name__,
                target_host,
            )
        return False, "Database connection unavailable"
