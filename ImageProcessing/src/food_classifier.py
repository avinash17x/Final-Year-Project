"""NutriGoa Phase 1 local inference (no API server or database required).

Run from ImageProcessing: python -m src.food_classifier --check
Only load model artifacts that you trust. Low confidence is not an
out-of-distribution detector.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
import time
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

DEFAULT_MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "classification" / "phase1"
SUPPORTED_LABELS = frozenset({
    "chapati", "dosa", "goan_fish_curry", "idli", "poha", "rice", "sol_kadhi", "upma"
})
ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
ALLOWED_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp"})
IMAGE_SIZE = (224, 224)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
DEFAULT_THRESHOLD = 0.65


class ClassifierError(RuntimeError):
    """Model artifact or inference contract could not be satisfied."""


class InvalidImageError(ValueError):
    """Input does not meet the supported image contract."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8-sig") as stream:
            result = json.load(stream)
    except (OSError, ValueError) as exc:
        raise ClassifierError(f"Cannot read {path.name}: {exc}") from exc
    if not isinstance(result, dict):
        raise ClassifierError(f"{path.name} must contain a JSON object.")
    return result


def validate_artifacts(model_dir: Path) -> tuple[list[str], dict]:
    mapping = read_json(model_dir / "class_mapping.json")
    metadata = read_json(model_dir / "model_metadata.json")
    classes = mapping.get("class_names")
    if (
        not isinstance(classes, list) or len(classes) < 2
        or any(not isinstance(label, str) for label in classes)
        or len(set(classes)) != len(classes)
        or not set(classes).issubset(SUPPORTED_LABELS)
    ):
        raise ClassifierError("Invalid or unsupported class_names.")
    if mapping.get("class_to_index") != {label: i for i, label in enumerate(classes)}:
        raise ClassifierError("class_to_index does not match class_names.")
    if mapping.get("index_to_class") != {str(i): label for i, label in enumerate(classes)}:
        raise ClassifierError("index_to_class does not match class_names.")
    expected = {
        "architecture": "MobileNetV3Small",
        "class_names": classes,
        "missing_classes": sorted(SUPPORTED_LABELS - set(classes)),
        "input_shape": [224, 224, 3],
        "input_color": "RGB",
        "input_dtype": "float32",
        "pixel_range": [0, 255],
        "normalization": "inside the MobileNetV3 model",
        "image_orientation": "Pillow ImageOps.exif_transpose",
        "resize": "Pillow ImageOps.contain, bilinear, centered",
        "padding_rgb": [127, 127, 127],
        "output": "softmax probabilities in class_names order",
    }
    for key, value in expected.items():
        actual = metadata.get(key)
        if key == "missing_classes" and isinstance(actual, list) and all(
            isinstance(item, str) for item in actual
        ):
            actual = sorted(actual)
        if actual != value:
            raise ClassifierError(f"Model metadata mismatch for {key!r}: {actual!r}")
    if not (model_dir / "model.keras").is_file():
        raise ClassifierError(f"model.keras not found in {model_dir}.")
    return classes, metadata


def preprocess_image(image_bytes: bytes) -> np.ndarray:
    """Reproduce exactly the training letterbox; do NOT divide pixels by 255."""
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
                resized = ImageOps.contain(image, IMAGE_SIZE, Image.Resampling.BILINEAR)
                canvas = Image.new("RGB", IMAGE_SIZE, (127, 127, 127))
                canvas.paste(resized, (
                    (IMAGE_SIZE[0] - resized.width) // 2,
                    (IMAGE_SIZE[1] - resized.height) // 2,
                ))
                return np.asarray(canvas, dtype=np.float32)[None, ...]
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
            Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise InvalidImageError("Invalid or corrupted image.") from exc


def load_keras_model(path: Path):
    # Import lazily: validation and preprocessing do not need TensorFlow.
    import tensorflow as tf
    return tf.keras.models.load_model(path, compile=False, safe_mode=True)


class FoodClassifier:
    """Load a trusted model once, then perform inference on uploaded images."""

    def __init__(
        self,
        model_dir: str | Path = DEFAULT_MODEL_DIR,
        threshold: float = DEFAULT_THRESHOLD,
        expected_sha256: str | None = None,
        *,
        model_loader=None,
    ):
        if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
            raise ValueError("Threshold must be finite and between 0 and 1.")
        self.threshold = float(threshold)
        self.model_dir = Path(model_dir)
        self.class_names, self.metadata = validate_artifacts(self.model_dir)
        self.model_path = self.model_dir / "model.keras"
        self.model_sha256 = sha256_file(self.model_path)
        if expected_sha256 and self.model_sha256.lower() != expected_sha256.strip().lower():
            raise ClassifierError("Model SHA-256 does not match the expected artifact.")
        try:
            self.model = (model_loader or load_keras_model)(self.model_path)
        except Exception as exc:
            raise ClassifierError(f"Model load failed: {exc}") from exc
        if tuple(self.model.input_shape) != (None, 224, 224, 3):
            raise ClassifierError(f"Unexpected model input shape: {self.model.input_shape}")
        if tuple(self.model.output_shape) != (None, len(self.class_names)):
            raise ClassifierError(f"Unexpected model output shape: {self.model.output_shape}")

    def _predict_batch(self, batch: np.ndarray, top_k: int = 3) -> dict:
        if not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")
        started = time.perf_counter()
        try:
            output = np.asarray(self.model(batch, training=False), dtype=np.float64)
        except Exception as exc:
            raise ClassifierError(f"Model inference failed: {exc}") from exc
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        if output.shape != (1, len(self.class_names)):
            raise ClassifierError(f"Unexpected prediction shape: {output.shape}.")
        probs = output[0]
        if (
            not np.isfinite(probs).all() or np.any(probs < 0) or np.any(probs > 1)
            or not np.isclose(probs.sum(), 1.0, atol=1e-4, rtol=0)
        ):
            raise ClassifierError("Model output is not a valid probability distribution.")
        order = np.argsort(-probs, kind="stable")
        first = int(order[0])
        confidence = float(probs[first])
        low_confidence = confidence < self.threshold
        return {
            "label": self.class_names[first],
            "confidence": confidence,
            "low_confidence": low_confidence,
            "decision": "low_confidence" if low_confidence else "candidate",
            "threshold": self.threshold,
            "top_k": [
                {"label": self.class_names[int(index)], "confidence": float(probs[index])}
                for index in order[:min(top_k, len(self.class_names))]
            ],
            "inference_ms": latency_ms,
        }

    def predict_bytes(self, image_bytes: bytes, top_k: int = 3) -> dict:
        return self._predict_batch(preprocess_image(image_bytes), top_k=top_k)

    def predict_path(self, path: str | Path, top_k: int = 3) -> dict:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_IMAGE_BYTES + 1)
        return self.predict_bytes(data, top_k=top_k)

    def check(self) -> dict:
        """Smoke test output shape and probabilities, not recognition accuracy."""
        self._predict_batch(np.full((1, 224, 224, 3), 127, dtype=np.float32))
        return {
            "status": "ok",
            "model_sha256": self.model_sha256,
            "architecture": self.metadata["architecture"],
            "class_names": self.class_names,
            "missing_classes": self.metadata["missing_classes"],
            "input_shape": list(self.model.input_shape),
            "output_shape": list(self.model.output_shape),
            "threshold": self.threshold,
            "warmup": "passed",
            "note": "Synthetic warmup verifies the inference contract, not accuracy.",
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="NutriGoa local food recognition")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--expected-sha256", help="Expected SHA-256 of the trusted model")
    parser.add_argument("--top-k", type=int, default=3)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--image", type=Path)
    actions.add_argument("--folder", type=Path, help="Predict all JPEG/PNG/WebP files recursively")
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be positive")
    try:
        classifier = FoodClassifier(args.model_dir, args.threshold, args.expected_sha256)
        if args.check:
            print(json.dumps(classifier.check(), indent=2))
        elif args.image is not None:
            print(json.dumps(classifier.predict_path(args.image, args.top_k), indent=2))
        else:
            if not args.folder.is_dir():
                raise ValueError(f"Not a directory: {args.folder}")
            paths = sorted(p for p in args.folder.rglob("*")
                           if p.is_file() and p.suffix.lower() in ALLOWED_SUFFIXES)
            if not paths:
                raise ValueError("No supported images found in the folder.")
            errors = 0
            for path in paths:
                row = {"image": path.relative_to(args.folder).as_posix()}
                try:
                    row.update(classifier.predict_path(path, args.top_k))
                except (OSError, ValueError, ClassifierError) as exc:
                    row["error"] = str(exc)
                    errors += 1
                print(json.dumps(row, ensure_ascii=True))
            return int(errors > 0)
    except (OSError, ValueError, ClassifierError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
