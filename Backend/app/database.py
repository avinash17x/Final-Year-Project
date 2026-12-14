from typing import Any, Dict, Generator
from urllib.parse import urlparse
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.config import Settings, get_settings


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class."""


def normalize_database_url(raw_url: str) -> str:
    """
    Ensure PostgreSQL URLs (such as Supabase connection strings) use the
    psycopg v3 SQLAlchemy dialect instead of defaulting to psycopg2.
    """
    cleaned = (raw_url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def is_supabase_host(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host.endswith(".supabase.co") or host.endswith(".supabase.com")


def build_connect_args(url: str, settings: Settings) -> Dict[str, Any]:
    """Build driver-specific connection arguments for SQLite or Supabase/Postgres."""
    if url.startswith("sqlite"):
        return {"check_same_thread": False}

    connect_args: Dict[str, Any] = {}
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    query = (parsed.query or "").lower()
    supabase = is_supabase_host(url)

    use_ssl = (
        settings.db_ssl_require
        if settings.db_ssl_require is not None
        else supabase
    )
    if use_ssl and "sslmode=" not in query:
        connect_args["sslmode"] = "require"

    # Supavisor Transaction Pooler (port 6543 / *.pooler.supabase.com) does not
    # support server-side prepared statements across pooled transactions.
    disable_prepared = (
        settings.db_disable_prepared_statements
        if settings.db_disable_prepared_statements is not None
        else ("pooler.supabase.com" in host or parsed.port == 6543)
    )
    if disable_prepared and url.startswith("postgresql+psycopg"):
        connect_args["prepare_threshold"] = None

    return connect_args


def _build_engine():
    settings = get_settings()
    url = normalize_database_url(settings.database_url)
    connect_args = build_connect_args(url, settings)
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args=connect_args,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a request-scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
