from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import (
    build_connect_args,
    get_db,
    normalize_database_url,
)


def test_normalize_database_url():
    assert (
        normalize_database_url("postgres://user:pw@db.abc.supabase.co:5432/postgres")
        == "postgresql+psycopg://user:pw@db.abc.supabase.co:5432/postgres"
    )
    assert (
        normalize_database_url("postgresql://user:pw@db.abc.supabase.co:5432/postgres")
        == "postgresql+psycopg://user:pw@db.abc.supabase.co:5432/postgres"
    )
    assert (
        normalize_database_url(
            "postgresql+psycopg://user:pw@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
        )
        == "postgresql+psycopg://user:pw@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
    )


def test_supabase_connect_args_ssl_and_pooler():
    settings = Settings()

    direct_url = normalize_database_url(
        "postgresql://postgres:secret@db.xyz.supabase.co:5432/postgres"
    )
    direct_args = build_connect_args(direct_url, settings)
    assert direct_args["sslmode"] == "require"
    assert "prepare_threshold" not in direct_args

    pooler_url = normalize_database_url(
        "postgresql://postgres.xyz:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
    )
    pooler_args = build_connect_args(pooler_url, settings)
    assert pooler_args["sslmode"] == "require"
    assert pooler_args["prepare_threshold"] is None

    explicit_ssl_url = normalize_database_url(
        "postgresql://postgres:secret@db.xyz.supabase.co:5432/postgres?sslmode=verify-full"
    )
    explicit_args = build_connect_args(explicit_ssl_url, settings)
    assert "sslmode" not in explicit_args


def test_database_health_endpoint(app_client):
    app, client = app_client
    res = client.get("/api/health/db")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["tables_ready"] is True
    assert body["missing_tables"] == []
    assert body["active_foods_count"] == 2

    def broken_db():
        raise SQLAlchemyError("supabase unreachable")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db
    err_res = client.get("/api/health/db")
    assert err_res.status_code == 503
