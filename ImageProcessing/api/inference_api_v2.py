
"""Experimental V2 service. Start on 127.0.0.1:8002 for local testing."""
from typing import Literal

from api.inference_api import PredictionResponse, create_app
from src.food_classifier_v2 import V2FoodClassifier, V2_THRESHOLD


class V2PredictionResponse(PredictionResponse):
    decision: Literal["candidate", "low_confidence", "unsupported_food"]


def load_v2():
    return V2FoodClassifier(threshold=V2_THRESHOLD)


app = create_app(
    classifier_factory=load_v2,
    response_schema=V2PredictionResponse,
    version="0.2.0-experimental",
    description="Private experimental Phase 1 V2 food classification service.",
)
