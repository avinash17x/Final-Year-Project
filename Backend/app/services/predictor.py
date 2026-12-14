import importlib
from typing import Protocol
import httpx
from pydantic import ValidationError
from app.config import Settings, get_settings
from app.schemas.food import PredictionResult


class PredictorUnavailableError(RuntimeError):
    """Raised when no ML inference provider is configured or reachable."""


class PredictorInferenceError(RuntimeError):
    """Raised when the ML provider fails or returns malformed output."""


class FoodPredictor(Protocol):
    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg") -> PredictionResult:
        ...


class UnavailablePredictor:
    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg") -> PredictionResult:
        raise PredictorUnavailableError(
            "ML image recognition model is not connected yet. Configure ML_MODE=module or ML_MODE=http once ImageProcessing is ready."
        )


class DevStubPredictor:
    """Explicit opt-in stub for local API wiring tests only."""

    def __init__(self, label: str, confidence: float) -> None:
        self._label = label
        self._confidence = confidence

    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg") -> PredictionResult:
        return PredictionResult(label=self._label, confidence=self._confidence)


class ModulePredictor:
    """Calls a Python module exposing predict(image_bytes) -> dict."""

    def __init__(self, module_path: str) -> None:
        self._module_path = module_path

    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg") -> PredictionResult:
        try:
            module = importlib.import_module(self._module_path)
            predict_fn = getattr(module, "predict", None)
            if predict_fn is None:
                raise PredictorUnavailableError(
                    f"Prediction module '{self._module_path}' has no 'predict' function."
                )
            raw = predict_fn(image_bytes)
            return PredictionResult.model_validate(raw)
        except PredictorUnavailableError:
            raise
        except ModuleNotFoundError as exc:
            raise PredictorUnavailableError(
                f"Prediction module '{self._module_path}' was not found."
            ) from exc
        except (ValidationError, TypeError, ValueError) as exc:
            raise PredictorInferenceError(
                "ML prediction module returned an invalid prediction shape."
            ) from exc
        except Exception as exc:
            raise PredictorInferenceError(
                "ML prediction module failed during inference."
            ) from exc


class HttpPredictor:
    """Calls an external ML microservice over HTTP POST."""

    def __init__(self, service_url: str, timeout_seconds: float) -> None:
        self._service_url = service_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def predict(self, image_bytes: bytes, content_type: str = "image/jpeg") -> PredictionResult:
        if not self._service_url:
            raise PredictorUnavailableError("ML_SERVICE_URL is not configured.")

        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.post(
                    self._service_url,
                    files={"image": ("dish.jpg", image_bytes, content_type or "image/jpeg")},
                )
            if response.status_code >= 500:
                raise PredictorUnavailableError("ML prediction service is unavailable.")
            if response.status_code >= 400:
                raise PredictorInferenceError(
                    f"ML prediction service rejected the image (HTTP {response.status_code})."
                )
            return PredictionResult.model_validate(response.json())
        except (PredictorUnavailableError, PredictorInferenceError):
            raise
        except httpx.TimeoutException as exc:
            raise PredictorUnavailableError("ML prediction service timed out.") from exc
        except httpx.RequestError as exc:
            raise PredictorUnavailableError("Could not reach ML prediction service.") from exc
        except (ValidationError, ValueError) as exc:
            raise PredictorInferenceError("Malformed response from ML prediction service.") from exc


def build_predictor(settings: Settings) -> FoodPredictor:
    mode = (settings.ml_mode or "unavailable").strip().lower()
    if mode == "dev_stub":
        return DevStubPredictor(
            label=settings.dev_stub_label,
            confidence=settings.dev_stub_confidence,
        )
    if mode == "module":
        return ModulePredictor(settings.prediction_module_path)
    if mode == "http":
        return HttpPredictor(
            service_url=settings.ml_service_url,
            timeout_seconds=settings.request_timeout_seconds,
        )
    return UnavailablePredictor()


def get_predictor() -> FoodPredictor:
    return build_predictor(get_settings())
