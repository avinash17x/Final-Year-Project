from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas.food import PredictionResult
from app.services.predictor import (
    PredictorInferenceError,
    PredictorUnavailableError,
    UnavailablePredictor,
)
from tests.conftest import set_predictor

VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class FakePredictor:
    def __init__(self, label: str, confidence: float):
        self.label = label
        self.confidence = confidence

    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg"):
        return PredictionResult(label=self.label, confidence=self.confidence)


class ErrorPredictor:
    def __init__(self, exc: Exception):
        self.exc = exc

    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg"):
        raise self.exc


def test_health_check(app_client):
    _, client = app_client
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "NutriGoa API"


def test_list_active_foods_excludes_inactive(app_client):
    _, client = app_client
    res = client.get("/api/foods")
    assert res.status_code == 200
    foods = res.json()
    ids = [item["food_id"] for item in foods]
    assert ids == ["FOOD001", "FOOD002"]
    assert foods[0]["nutrition"]["calories_kcal_per_100g"] == 158.0
    assert foods[1]["nutrition"] is None


def test_get_food_detail_and_nutrition(app_client):
    _, client = app_client
    res = client.get("/api/foods/FOOD001")
    assert res.status_code == 200
    assert res.json()["food_name"] == "Poha"

    n_res = client.get("/api/foods/FOOD001/nutrition")
    assert n_res.status_code == 200
    assert n_res.json()["protein_g_per_100g"] == 3.1

    assert client.get("/api/foods/FOOD999").status_code == 404
    assert client.get("/api/foods/FOOD002/nutrition").status_code == 404


def test_recognize_food_success_with_png(app_client):
    app, client = app_client
    set_predictor(app, FakePredictor("poha", 0.94))

    res = client.post(
        "/api/food/recognize",
        files={"image": ("poha.png", VALID_PNG, "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["food_id"] == "FOOD001"
    assert body["confidence"] == 0.94
    assert body["low_confidence"] is False
    assert body["nutrition"]["calories_kcal_per_100g"] == 158.0


def test_recognize_food_low_confidence_hides_nutrition(app_client):
    app, client = app_client
    set_predictor(app, FakePredictor("poha", 0.42))

    res = client.post(
        "/api/food/recognize",
        files={"image": ("blurry.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["food_id"] == "FOOD001"
    assert body["confidence"] == 0.42
    assert body["low_confidence"] is True
    assert body["nutrition"] is None


def test_recognize_food_missing_nutrition_row(app_client):
    app, client = app_client
    set_predictor(app, FakePredictor("upma", 0.91))

    res = client.post(
        "/api/food/recognize",
        files={"image": ("upma.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["food_id"] == "FOOD002"
    assert body["low_confidence"] is False
    assert body["nutrition"] is None


def test_recognize_food_unknown_and_unmapped_labels(app_client):
    app, client = app_client

    set_predictor(app, FakePredictor("unknown", 0.30))
    res_unknown = client.post(
        "/api/food/recognize",
        files={"image": ("mystery.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res_unknown.status_code == 422

    set_predictor(app, FakePredictor("pizza", 0.88))
    res_unmapped = client.post(
        "/api/food/recognize",
        files={"image": ("pizza.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res_unmapped.status_code == 404


def test_recognize_food_predictor_unavailable_and_failed(app_client):
    app, client = app_client

    set_predictor(app, UnavailablePredictor())
    res_unavail = client.post(
        "/api/food/recognize",
        files={"image": ("dish.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res_unavail.status_code == 503

    set_predictor(app, ErrorPredictor(PredictorInferenceError("Model crashed")))
    res_err = client.post(
        "/api/food/recognize",
        files={"image": ("dish.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res_err.status_code == 502


def test_recognize_food_image_validation_errors(app_client):
    app, client = app_client
    set_predictor(app, FakePredictor("poha", 0.95))

    # Unsupported MIME type
    res_mime = client.post(
        "/api/food/recognize",
        files={"image": ("notes.txt", b"hello world", "text/plain")},
    )
    assert res_mime.status_code == 415

    # Empty image
    res_empty = client.post(
        "/api/food/recognize",
        files={"image": ("empty.jpg", b"", "image/jpeg")},
    )
    assert res_empty.status_code == 400

    # Corrupted magic bytes claiming to be JPEG
    res_corrupt = client.post(
        "/api/food/recognize",
        files={"image": ("fake.jpg", b"not-an-image-bytes", "image/jpeg")},
    )
    assert res_corrupt.status_code == 400

    # Oversized upload
    app.dependency_overrides[get_settings] = lambda: Settings(max_upload_bytes=16)
    res_large = client.post(
        "/api/food/recognize",
        files={"image": ("big.jpg", VALID_JPEG, "image/jpeg")},
    )
    assert res_large.status_code == 413


def test_database_error_returns_503(app_client):
    app, client = app_client

    def broken_db():
        raise SQLAlchemyError("connection refused")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db
    res = client.get("/api/foods")
    assert res.status_code == 503
    assert "Database" in res.json()["detail"]
