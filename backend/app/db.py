"""SQLAlchemy engine/session management and advisory lock helper."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Shared transaction advisory lock key serializing all source mutations.
SOURCE_MUTATOR_LOCK_KEY = 726202601


class Base(DeclarativeBase):
    """Declarative base for mock environment ORM models."""


def create_db_engine(db_url: str) -> Engine:
    return create_engine(
        db_url,
        future=True,
        pool_pre_ping=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def acquire_source_mutator_lock(session: Session) -> None:
    """Acquire transaction-scoped advisory lock held until commit or rollback."""
    session.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": SOURCE_MUTATOR_LOCK_KEY},
    )


def get_session(factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = factory()
    try:
        yield session
    finally:
        session.close()
