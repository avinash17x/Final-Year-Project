"""Local NutriGoa inference service.

Install this file as ImageProcessing/api/inference_api.py and run:
    python -m uvicorn api.inference_api:app --host 127.0.0.1 --port 8001

The backend sends multipart "image" and reads label/confidence. This is
a private local service, not a replacement for the application's backend.
"""
from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse

from src.food_classifier import (
    ClassifierError,
    FoodClassifier,
    InvalidImageError,
    MAX_IMAGE_BYTES,
)

LOGGER = logging.getLogger(__name__)
PHASE1_MODEL_SHA256 = "2d858950b672379158acd74c22512cd1e65f573206b809b69dbc46878cd161ac"
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
# Allow multipart framing without increasing the actual image-size limit.
MAX_REQUEST_BYTES = MAX_IMAGE_BYTES + 256 * 1024


class Candidate(BaseModel):
    label: str
    confidence: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)


class PredictionResponse(Candidate):
    low_confidence: bool
    decision: Literal["candidate", "low_confidence"]
    threshold: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    top_k: list[Candidate]
    inference_ms: float = Field(ge=0.0, allow_inf_nan=False)


class PredictBodyLimit:
    """Bound request bytes before multipart parsing, including chunked requests."""

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"].rstrip("/") != "/predict"
        ):
            await self.app(scope, receive, send)
            return

        for key, value in scope.get("headers", []):
            if key.lower() == b"content-length":
                try:
                    length = int(value)
                    if length < 0:
                        raise ValueError
                except ValueError:
                    response = JSONResponse(
                        {"detail": "Invalid Content-Length."}, status_code=400
                    )
                    await response(scope, receive, send)
                    return
                if length > self.max_bytes:
                    await self._too_large(scope, receive, send)
                    return

        data = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            if len(data) + len(chunk) > self.max_bytes:
                await self._too_large(scope, receive, send)
                return
            data.extend(chunk)
            if not message.get("more_body", False):
                break

        payload = bytes(data)
        del data
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": payload, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)

    async def _too_large(self, scope, receive, send):
        response = JSONResponse(
            {"detail": "Image upload exceeds the allowed request size."},
            status_code=413,
        )
        await response(scope, receive, send)


def load_phase1():
    # Check the exact trusted V1 artifact before deserializing it.
    return FoodClassifier(threshold=0.65, expected_sha256=PHASE1_MODEL_SHA256)


def create_app(classifier_factory=load_phase1, *,
               response_schema=PredictionResponse,
               version="0.1.0",
               description="Private Phase 1 food classification service.") -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # One model per process, not one model per request.
        classifier = classifier_factory()
        health = classifier.check()
        if health.get("status") != "ok" or health.get("warmup") != "passed":
            raise RuntimeError("Food recognition model did not pass its startup check.")
        app.state.classifier = classifier
        app.state.model_health = health
        app.state.inference_lock = threading.Lock()
        try:
            yield
        finally:
            app.state.classifier = None
            app.state.model_health = None

    app = FastAPI(
        title="NutriGoa ML Inference API",
        version=version,
        description=description,
        lifespan=lifespan,
    )
    app.add_middleware(PredictBodyLimit)

    @app.get("/")
    @app.get("/health")
    def health(request: Request):
        model_health = getattr(request.app.state, "model_health", None)
        if not model_health:
            raise HTTPException(status_code=503, detail="Model is not ready.")
        return {
            "service": "NutriGoa ML Inference API",
            "version": version,
            **model_health,
            "unsupported_food_rejection_validated": False,
        }

    @app.post("/predict", response_model=response_schema)
    def predict(request: Request, image: UploadFile = File(...)):
        # Synchronous route: FastAPI runs blocking CPU work in a worker thread.
        try:
            mime = (image.content_type or "").split(";", 1)[0].strip().lower()
            if mime not in ALLOWED_MIME_TYPES:
                raise HTTPException(
                    status_code=415,
                    detail="Only JPEG, PNG and WebP images are supported.",
                )

            data = image.file.read(MAX_IMAGE_BYTES + 1)
            if not data:
                raise HTTPException(status_code=400, detail="Uploaded image is empty.")
            if len(data) > MAX_IMAGE_BYTES:
                raise HTTPException(status_code=413, detail="Image exceeds 10 MiB.")

            classifier = getattr(request.app.state, "classifier", None)
            if classifier is None:
                raise HTTPException(status_code=503, detail="Model is not ready.")

            try:
                # Avoid concurrent calls on the same local model; one worker process
                # is recommended for the prototype.
                with request.app.state.inference_lock:
                    result = classifier.predict_bytes(data, top_k=3)
                return response_schema.model_validate(result)
            except InvalidImageError as exc:
                raise HTTPException(
                    status_code=400, detail="Invalid or corrupted image."
                ) from exc
            except ClassifierError as exc:
                LOGGER.exception("Food classification failed.")
                raise HTTPException(
                    status_code=503, detail="Food recognition is temporarily unavailable."
                ) from exc
            except Exception as exc:
                LOGGER.exception("Unexpected inference failure.")
                raise HTTPException(
                    status_code=503, detail="Food recognition is temporarily unavailable."
                ) from exc
        finally:
            image.file.close()

    return app


app = create_app()
