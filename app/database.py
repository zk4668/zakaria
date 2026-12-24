"""الـ engine والـ session."""
from __future__ import annotations

from collections.abc import Iterator
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from app.config import DB, DB_NAME


DATABASE_URL = URL.create("postgresql+psycopg", username=DB["user"], password=DB["password"],
                          host=DB["host"], port=int(DB["port"]), database=DB_NAME)


SQL_ECHO = False


engine = create_engine(DATABASE_URL, echo=SQL_ECHO, pool_pre_ping=True)


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Dependency: session واحد لكل request، يُغلق (rollback ضمني) إذا ما صار commit."""
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
