from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app
from app.models.food import Food, Nutrition
from app.services.predictor import get_predictor


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine, tables=[Food.__table__, Nutrition.__table__])
    session = TestingSessionLocal()

    # Seed active and inactive test fixtures (test-only values)
    poha = Food(
        food_id="FOOD001",
        food_name="Poha",
        model_label="poha",
        category="Breakfast",
        description="Tempered flattened rice",
        preparation_description="Prepared kanda poha per 100 g.",
        is_active=True,
    )
    poha_nutrition = Nutrition(
        food_id="FOOD001",
        calories_kcal_per_100g=Decimal("158.00"),
        protein_g_per_100g=Decimal("3.10"),
        carbohydrates_g_per_100g=Decimal("27.40"),
        fat_g_per_100g=Decimal("4.10"),
        fibre_g_per_100g=Decimal("1.90"),
        data_source="Test fixture",
        source_url="https://example.org/test",
    )
    upma_no_nutrition = Food(
        food_id="FOOD002",
        food_name="Upma",
        model_label="upma",
        category="Breakfast",
        description="Roasted semolina porridge",
        preparation_description="Cooked rava upma per 100 g.",
        is_active=True,
    )
    inactive_dish = Food(
        food_id="FOOD999",
        food_name="Inactive Dish",
        model_label="inactive_dish",
        category="Other",
        is_active=False,
    )

    session.add_all([poha, poha_nutrition, upma_no_nutrition, inactive_dish])
    session.commit()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine, tables=[Food.__table__, Nutrition.__table__])


@pytest.fixture()
def app_client(db_session):
    app = create_app()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield app, client
    app.dependency_overrides.clear()


def set_predictor(app, predictor_instance):
    app.dependency_overrides[get_predictor] = lambda: predictor_instance
