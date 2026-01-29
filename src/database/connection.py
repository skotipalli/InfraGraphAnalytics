"""Database connection management for PostgreSQL."""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_settings
from src.models import Base


_engine: Engine | None = None
_session_factory: sessionmaker | None = None


def get_engine() -> Engine:
    """Get or create SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.postgres_url,
            pool_size=5,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=1800,
            echo=settings.debug,
        )
    return _engine


def get_session_factory() -> sessionmaker:
    """Get or create session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get database session as context manager."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_database() -> None:
    """Initialize database schema and extensions."""
    engine = get_engine()

    # Enable pgvector extension
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()

    # Create all tables
    Base.metadata.create_all(bind=engine)


def drop_all_tables() -> None:
    """Drop all tables (use with caution)."""
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)


# Async support (optional)
try:
    from sqlalchemy.ext.asyncio import (
        AsyncEngine,
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    _async_engine: AsyncEngine | None = None
    _async_session_factory: async_sessionmaker | None = None

    def get_async_engine() -> AsyncEngine:
        """Get or create async SQLAlchemy engine."""
        global _async_engine
        if _async_engine is None:
            settings = get_settings()
            _async_engine = create_async_engine(
                settings.postgres_async_url,
                pool_size=5,
                max_overflow=10,
                pool_timeout=30,
                pool_recycle=1800,
                echo=settings.debug,
            )
        return _async_engine

    def get_async_session_factory() -> async_sessionmaker:
        """Get or create async session factory."""
        global _async_session_factory
        if _async_session_factory is None:
            _async_session_factory = async_sessionmaker(
                bind=get_async_engine(),
                class_=AsyncSession,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
            )
        return _async_session_factory

    async def get_async_session() -> AsyncSession:
        """Get async database session."""
        return get_async_session_factory()()

except ImportError:
    # asyncpg not installed
    def get_async_engine():
        raise ImportError("asyncpg required for async support")

    def get_async_session():
        raise ImportError("asyncpg required for async support")
