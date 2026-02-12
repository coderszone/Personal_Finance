from __future__ import annotations

from typing import Generator

from sqlalchemy.orm import Session

from app.db import get_db_session


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a SQLAlchemy Session."""
    with get_db_session() as db:
        yield db
