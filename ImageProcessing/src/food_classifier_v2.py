
"""Experimental V2 inference profile. The V1 classifier remains unchanged."""
from __future__ import annotations

import io
import math
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from src.food_classifier import (
    ALLOWED_FORMATS, IMAGE_SIZE, MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS,
    ClassifierError, FoodClassifier, InvalidImageError,
    load_keras_model, read_json, sha256_file,
)

V2_MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "v2_candidate"
V2_MODEL_SHA256 = "c0f79f81f65cd5259bc739c7d7169e995fab133985797b36b519d12f5afb16ac"
V2_CLASSES = [
    "chapati", "dosa", "idli", "poha", "rice", "upma", "sol_kadhi", "other_food"
]
V2_THRESHOLD = 0.65
REJECTION_CLASS = "other_food"


def validate_v2_artifacts(model_dir: Path):
    mapping = read_json(model_dir / "class_mapping.json")
    metadata = read_json(model_dir / "model_metadata.json")
    if mapping.get("class_names") != V2_CLASSES:
        raise ClassifierError("Unexpected V2 class order.")
    if mapping.get("class_to_index") != {label: i for i, label in enumerate(V2_CLASSES)}:
        raise ClassifierError("Invalid V2 class_to_index.")
    if mapping.get("index_to_class") != {str(i): label for i, label in enumerate(V2_CLASSES)}:
        raise ClassifierError("Invalid V2 index_to_class.")

    expected = {
        "status": "experimental_candidate_not_deployed",
        "architecture": "EfficientNetV2B0",
        "class_names": V2_CLASSES,
        "missing_classes": ["goan_fish_curry"],
        "experimental_classes": ["sol_kadhi"],
        "rejection_class": REJECTION_CLASS,
        "input_shape": [None, 224, 224, 3],
        "output_shape": [None, 8],
        "input_preprocessing": {
            "apply_exif_orientation": True,
            "color": "RGB",
            "resize": "stretch_bilinear_pillow",
            "pixel_range": [0, 255],
            "dtype": "float32",
            "normalization": "included_in_model",
            "external_divide_by_255": False,
        },
        "output_type": "softmax_probabilities",
        "rejection_threshold": 0.0,
        "threshold_selection": "validation_only",
        "unsupported_food_rejection_validated": False,
        "model_sha256": V2_MODEL_SHA256,
    }
    for key, expected_value in expected.items():
        if metadata.get(key) != expected_value:
            raise ClassifierError(f"V2 metadata mismatch: {key}")
    path = model_dir / "food_classifier_v2.keras"
    if not path.is_file() or sha256_file(path) != V2_MODEL_SHA256:
        raise ClassifierError("V2 model missing or SHA-256 mismatch.")
    return list(V2_CLASSES), metadata


def preprocess_v2(image_bytes: bytes) -> np.ndarray:
    """Use V2's stretch resize, not V1's letterbox. Do not divide by 255."""
    if not image_bytes:
        raise InvalidImageError("Empty image.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise InvalidImageError("Image exceeds 10 MiB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as original:
                if original.format not in ALLOWED_FORMATS:
                    raise InvalidImageError("Only JPEG, PNG and WebP are supported.")
                width, height = original.size
                if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                    raise InvalidImageError("Invalid dimensions or image exceeds 40 megapixels.")
                original.verify()
            with Image.open(io.BytesIO(image_bytes)) as original:
                image = ImageOps.exif_transpose(original).convert("RGB")
                resized = image.resize(IMAGE_SIZE, Image.Resampling.BILINEAR)
                return np.asarray(resized, dtype=np.float32)[None, ...]
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
            Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImageError("Invalid or corrupted image.") from exc


class V2FoodClassifier(FoodClassifier):
    """Reuse V1's validated output and file inference methods, with a V2 profile."""

    def __init__(self, model_dir: str | Path = V2_MODEL_DIR,
                 threshold: float = V2_THRESHOLD, *, model_loader=None):
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("Threshold must be finite and between 0 and 1.")
        self.threshold = float(threshold)
        self.model_dir = Path(model_dir)
        self.class_names, self.metadata = validate_v2_artifacts(self.model_dir)
        self.model_path = self.model_dir / "food_classifier_v2.keras"
        self.model_sha256 = V2_MODEL_SHA256
        try:
            self.model = (model_loader or load_keras_model)(self.model_path)
        except Exception as exc:
            raise ClassifierError(f"V2 model load failed: {exc}") from exc
        if tuple(self.model.input_shape) != (None, 224, 224, 3):
            raise ClassifierError("Unexpected V2 input shape.")
        if tuple(self.model.output_shape) != (None, len(self.class_names)):
            raise ClassifierError("Unexpected V2 output shape.")

    def _predict_batch(self, batch: np.ndarray, top_k: int = 3) -> dict:
        result = super()._predict_batch(batch, top_k=top_k)
        # Reject the other_food class at ANY score. The numeric low_confidence
        # field continues to describe whether the score falls below threshold.
        if result["label"] == REJECTION_CLASS:
            result["decision"] = "unsupported_food"
        return result

    def predict_bytes(self, image_bytes: bytes, top_k: int = 3) -> dict:
        return self._predict_batch(preprocess_v2(image_bytes), top_k=top_k)

    def check(self) -> dict:
        health = super().check()
        health.update({
            "model_profile": "phase1_v2_candidate",
            "experimental": True,
            "experimental_classes": ["sol_kadhi"],
            "rejection_class": REJECTION_CLASS,
            "threshold_status": "provisional_not_calibrated_on_fresh_camera_data",
            "training_validation_selected_threshold": self.metadata["rejection_threshold"],
            "unsupported_food_rejection_validated": False,
        })
        return health
