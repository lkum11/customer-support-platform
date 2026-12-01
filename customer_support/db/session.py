"""
session.py — database connection and session management.

Owns the single SQLAlchemy engine and session factory for the whole app.
Everything that touches Postgres imports from here, so connection settings,
pooling and (later) a managed-DB swap live in one place.
"""

from contextlib import contextmanager

from sqlalchemy import create_engine
from collections.abc import Generator
from sqlalchemy.orm import sessionmaker, Session

from customer_support.config import DATABASE_URL

# The engine manages the connection pool to Postgres. One per process.
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Factory that produces new Session objects. One session = one unit of work.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def get_session() -> Generator[Session]:
    """Provide a transactional session scope.

    Commits on success, rolls back on error, and always closes the session.
    Use as:  with get_session() as db: ...
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()