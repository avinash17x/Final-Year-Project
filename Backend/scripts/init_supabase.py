"""
Apply Database/schema.sql and Database/seed.sql to the configured PostgreSQL /
Supabase database in Backend/.env.

Usage (from Backend/):
    .\.venv\Scripts\python.exe scripts/init_supabase.py
"""

from pathlib import Path
import sys
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database import engine, normalize_database_url  # noqa: E402


def main() -> int:
    settings = get_settings()
    normalized = normalize_database_url(settings.database_url)
    if normalized.startswith("postgresql+psycopg://postgres:postgres@localhost"):
        print(
            "Warning: DATABASE_URL is still pointing to the default local placeholder.\n"
            "Create Backend/.env from Backend/.env.example and set your Supabase DATABASE_URL first."
        )
        return 1

    schema_path = REPO_ROOT / "Database" / "schema.sql"
    seed_path = REPO_ROOT / "Database" / "seed.sql"

    schema_sql = schema_path.read_text(encoding="utf-8")
    seed_sql = seed_path.read_text(encoding="utf-8")

    # Execute SQL statements via raw DBAPI connection so multi-statement scripts run cleanly
    with engine.begin() as conn:
        raw_conn = conn.connection
        with raw_conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute(seed_sql)

        active_count = conn.execute(
            text("SELECT COUNT(*) FROM public.foods WHERE is_active = TRUE")
        ).scalar_one()
        nutrition_count = conn.execute(
            text("SELECT COUNT(*) FROM public.nutrition")
        ).scalar_one()

    print("Supabase schema and food catalogue applied successfully.")
    print(f"Active foods in public.foods: {active_count}")
    print(f"Nutrition rows in public.nutrition: {nutrition_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
