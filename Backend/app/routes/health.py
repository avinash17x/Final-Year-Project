from fastapi import APIRouter, Depends
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session
from app.config import Settings, get_settings
from app.database import get_db
from app.models.food import Food
from app.schemas.food import DatabaseHealthResponse, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Basic root/health endpoint for client connectivity checks."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        ml_mode=settings.ml_mode,
    )


@router.get("/api/health/db", response_model=DatabaseHealthResponse)
def database_health_check(db: Session = Depends(get_db)) -> DatabaseHealthResponse:
    """Verify PostgreSQL/Supabase connectivity and required schema tables."""
    db.execute(text("SELECT 1"))
    inspector = inspect(db.get_bind())
    existing_tables = set(inspector.get_table_names())
    required_tables = ["foods", "nutrition", "users"]
    missing = [name for name in required_tables if name not in existing_tables]

    if missing:
        return DatabaseHealthResponse(
            status="schema_incomplete",
            database="connected",
            tables_ready=False,
            missing_tables=missing,
            active_foods_count=0,
        )

    active_count = db.scalar(
        select(func.count(Food.food_id)).where(Food.is_active.is_(True))
    ) or 0
    return DatabaseHealthResponse(
        status="ok",
        database="connected",
        tables_ready=True,
        missing_tables=[],
        active_foods_count=int(active_count),
    )
