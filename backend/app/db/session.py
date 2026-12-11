"""Database engine, session factory, and FastAPI dependency provider."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.mixins import attach_sqlite_fk_pragma


def build_engine(settings: Settings | None = None) -> Engine:
    """Construct a configured SQLAlchemy engine for PostgreSQL or SQLite."""
    cfg = settings or get_settings()
    kwargs: dict = {"echo": cfg.DB_ECHO, "future": True}
    if cfg.is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = cfg.DB_POOL_SIZE
        kwargs["max_overflow"] = cfg.DB_MAX_OVERFLOW
        kwargs["pool_pre_ping"] = True
    engine = create_engine(cfg.DATABASE_URL, **kwargs)
    attach_sqlite_fk_pragma(engine)
    return engine


engine: Engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a managed database session per HTTP request."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def db_transaction(session_factory=SessionLocal) -> Generator[Session, None, None]:
    """Context manager for background tasks and CLI scripts needing atomic transactions."""
    db = session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
