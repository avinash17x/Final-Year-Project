
"""V2 rejection contract regression tests (uses existing SQLite fixtures)."""
import asyncio
import importlib

import httpx
import pytest

from app.schemas.food import PredictionResult
from app.services.predictor import HttpPredictor, PredictorInferenceError
from tests.conftest import set_predictor

VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


class V2PredictorStub:
    def __init__(self, **payload):
        self.result = PredictionResult.model_validate(payload)

    async def predict(self, image_bytes, content_type="image/jpeg"):
        return self.result


def recognize(client):
    return client.post(
        "/api/food/recognize",
        files={"image": ("dish.jpg", VALID_JPEG, "image/jpeg")},
    )


@pytest.mark.parametrize("payload", [
    {"label": "other_food", "confidence": .992, "decision": "unsupported_food",
     "low_confidence": False},
    {"label": "other_food", "confidence": .99},
    {"label": "other_food", "confidence": .99, "decision": "candidate"},
    {"label": "poha", "confidence": .99, "decision": "unsupported_food"},
])
def test_unsupported_food_never_queries_catalogue(app_client, monkeypatch, payload):
    app, client = app_client
    route = importlib.import_module("app.routes.recognize")

    def forbidden_lookup(*args, **kwargs):
        raise AssertionError("Unsupported result reached catalogue lookup")

    monkeypatch.setattr(route, "get_active_food_by_label", forbidden_lookup)
    set_predictor(app, V2PredictorStub(**payload))
    response = recognize(client)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert "nutrition" not in response.json()


@pytest.mark.parametrize("payload", [
    {"label": "poha", "confidence": .99, "decision": "low_confidence",
     "low_confidence": False},
    {"label": "poha", "confidence": .99, "decision": "candidate",
     "low_confidence": True},
    {"label": "poha", "confidence": .35, "decision": "candidate",
     "low_confidence": False},
    {"label": "poha", "confidence": .35},  # Legacy module/stub compatibility.
])
def test_uncertain_predictions_hide_nutrition(app_client, payload):
    app, client = app_client
    set_predictor(app, V2PredictorStub(**payload))
    response = recognize(client)
    assert response.status_code == 200
    body = response.json()
    assert body["food_id"] == "FOOD001"
    assert body["decision"] == "low_confidence"
    assert body["low_confidence"] is True
    assert body["nutrition"] is None


@pytest.mark.parametrize("payload", [
    {"label": "poha", "confidence": .94, "decision": "candidate",
     "low_confidence": False},
    {"label": "poha", "confidence": .94},  # Legacy provider.
])
def test_accepted_prediction_retains_nutrition(app_client, payload):
    app, client = app_client
    set_predictor(app, V2PredictorStub(**payload))
    response = recognize(client)
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "candidate"
    assert body["low_confidence"] is False
    assert body["nutrition"]["calories_kcal_per_100g"] == 158.0


@pytest.mark.parametrize("payload, expected", [
    ({"label": "other_food", "confidence": .992, "decision": "unsupported_food",
      "low_confidence": False, "threshold": .65}, "unsupported_food"),
    ({"label": "upma", "confidence": .359, "decision": "low_confidence",
      "low_confidence": True}, "low_confidence"),
    ({"label": "poha", "confidence": .94, "decision": "candidate"}, "candidate"),
    ({"label": "poha", "confidence": .94}, None),
])
def test_http_predictor_preserves_decision(monkeypatch, payload, expected):
    real_client = httpx.AsyncClient

    def fake_client(*args, **kwargs):
        transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
        return real_client(*args, transport=transport, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", fake_client)
    result = asyncio.run(HttpPredictor("http://ml.invalid/predict", 5).predict(VALID_JPEG))
    assert result.decision == expected
    assert result.low_confidence == payload.get("low_confidence")


def test_http_predictor_rejects_unknown_decision(monkeypatch):
    real_client = httpx.AsyncClient
    def fake_client(*args, **kwargs):
        payload = {"label": "poha", "confidence": .99, "decision": "invalid"}
        transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
        return real_client(*args, transport=transport, **kwargs)
    monkeypatch.setattr(httpx, "AsyncClient", fake_client)
    with pytest.raises(PredictorInferenceError):
        asyncio.run(HttpPredictor("http://ml.invalid/predict", 5).predict(VALID_JPEG))
