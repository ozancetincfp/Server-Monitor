from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from core.config import settings

IS_SQLITE = settings.database_url.startswith("sqlite")

# The engine is the ONE connection point to the database, used by the whole NOC.
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
)


@event.listens_for(engine, "connect")
def _turn_on_sqlite_foreign_keys(dbapi_connection, connection_record):
    # SQLite ignores foreign keys unless this is switched on for every connection.
    if IS_SQLITE:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# A factory that opens a new session (a "conversation" with the database).
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Every model (table) inherits from this, so they all belong to one database."""


class UTCDateTime(TypeDecorator):
    """A date and time that is always stored and returned in UTC.

    SQLite forgets the time zone when it saves a date; this puts UTC back on
    every value it reads, so all times in the NOC can be compared safely.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Times must include a time zone, for example datetime.now(UTC)")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def utc_now() -> datetime:
    return datetime.now(UTC)


def get_db() -> Iterator[Session]:
    """Give one request its own session, and always close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_ready(db_engine=engine) -> None:
    """Stop with a clear message if the database was never set up with Alembic."""
    if not inspect(db_engine).has_table("alembic_version"):
        raise RuntimeError("The database has no tables yet. In the noc folder, run: alembic upgrade head")
