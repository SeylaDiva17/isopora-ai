import os
from collections.abc import Generator
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

load_dotenv()


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


def _normalize_database_url(url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg (v3) driver."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _get_database_url(env_var: str = "DATABASE_URL") -> str:
    url = os.getenv(env_var)
    if not url:
        raise RuntimeError(
            f"Environment variable '{env_var}' is not set. "
            "Run `neon deploy` or set it in your .env file."
        )
    return _normalize_database_url(url)


# Neon's DATABASE_URL uses the PgBouncer pooler (-pooler).
# In serverless runtimes like Vercel Functions, NullPool delegates pooling
# to Neon's PgBouncer and avoids leaking idle client connections.
DATABASE_URL = _get_database_url("DATABASE_URL")
engine: Engine = create_engine(
    DATABASE_URL,
    poolclass=NullPool,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_unpooled_engine() -> Engine:
    """Return a direct (unpooled) engine for migrations and DDL operations."""
    raw_url = os.getenv("DATABASE_URL_UNPOOLED") or os.getenv("DATABASE_URL")
    if not raw_url:
        raise RuntimeError("Neither DATABASE_URL_UNPOOLED nor DATABASE_URL is set.")
    return create_engine(_normalize_database_url(raw_url), poolclass=NullPool)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection(db: Session | None = None) -> dict[str, Any]:
    """Run a lightweight query against Neon Postgres to verify connectivity."""
    own_session = db is None
    session = db or SessionLocal()
    try:
        row = session.execute(
            text(
                "SELECT current_database() AS db, "
                "current_user AS user, "
                "version() AS version, "
                "now() AS server_time"
            )
        ).mappings().one()
        return {
            "status": "ok",
            "database": row["db"],
            "user": row["user"],
            "version": row["version"],
            "server_time": row["server_time"].isoformat(),
            "neon_branch": os.getenv("NEON_BRANCH", "unknown"),
        }
    finally:
        if own_session:
            session.close()

