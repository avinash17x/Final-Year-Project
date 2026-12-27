# NutriGoa - Image Processing

## Phase 1 V2

Status: Functional experimental release candidate.
Independent mobile-camera validation is pending.

## Model

- Architecture: EfficientNetV2B0
- Framework: TensorFlow / Keras
- TensorFlow: 2.22.0
- Keras: 3.15.1
- Input: 224 x 224 RGB
- Output: 8 classes
- Runtime confidence threshold: 0.65 (provisional)

## Dataset

| Source | Selected images |
|---|---:|
| Original V1 dataset | 741 |
| Khana dataset | 4624 |
| FYP dataset | 15 |
| Total | 5380 |

| Split | Images |
|---|---:|
| Training | 3769 |
| Validation | 805 |
| Testing | 806 |

No cross-split exact-hash or known split-group overlaps
were reported during dataset preparation.

## Supported recognition classes

- Chapati
- Dosa
- Idli
- Poha
- Rice
- Upma
- Sol Kadhi (experimental)

The eighth model class, other_food, is used for rejection
of selected unsupported foods.

Goan fish curry is available in the nutrition catalogue
but is not supported by the Phase 1 classifier.

## Evaluation

| Metric | Result |
|---|---:|
| Overall raw test accuracy | 92.93% |
| Overall test macro F1 | 88.53% |
| Fine-tuned validation accuracy | 94.66% |
| Fine-tuned validation macro F1 | 92.58% |
| V1 frozen benchmark accuracy | 86.49% |

These metrics describe dataset-based evaluation.
The validation-selected rejection threshold was 0.0,
whereas the local runtime uses a provisional threshold
of 0.65. Runtime rejection performance is not calibrated.

## Model installation

Model weights and raw datasets are excluded from Git.

Obtain the authorized Phase 1 V2 artifact archive
from the project maintainer and extract it into:

    ImageProcessing/models/v2_candidate/

Expected model file:

    food_classifier_v2.keras

Expected model SHA-256:

    c0f79f81f65cd5259bc739c7d7169e995fab133985797b36b519d12f5afb16ac

Preserve the model metadata and evaluation artifacts.

## Start V2 inference

From the ImageProcessing directory, using the configured
Python virtual environment:

    .\.venv\Scripts\python.exe -m uvicorn api.inference_api_v2:app --host 127.0.0.1 --port 8002

Endpoints:

- GET /health
- POST /predict

Backend local environment configuration:

    ML_MODE=http
    ML_SERVICE_URL=http://127.0.0.1:8002/predict
    CONFIDENCE_THRESHOLD=0.65

The V1 model is retained separately.

## Nutrition

Nutrition values are reference estimates per 100 g,
not measurements of the photographed meal.
Regional nutrition estimates are provisional.

## Known limitations

- Khana labels are sample-screened, not fully verified.
- Upma has only five held-out test images.
- Sol Kadhi recognition remains experimental.
- Independent camera validation is pending.
- Unknown-object rejection is not guaranteed.
- Goan fish curry recognition is planned for Phase 2.

## Integration verification

- Model loading and warm-up passed.
- Backend recognition tests: 25 passed.
- Android Expo export passed.
- Mobile gallery image recognition smoke testing passed.
- Clean-environment installation is not yet verified.
