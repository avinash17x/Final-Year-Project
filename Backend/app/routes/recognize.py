from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from app.config import Settings, get_settings
from app.database import get_db
from app.schemas.food import NutritionOut, RecognizeResponse
from app.services.food_service import get_active_food_by_label
from app.services.image_validator import validate_and_read_image
from app.services.predictor import (
    FoodPredictor,
    PredictorInferenceError,
    PredictorUnavailableError,
    get_predictor,
)

router = APIRouter(prefix="/api/food", tags=["recognition"])


@router.post("/recognize", response_model=RecognizeResponse)
async def recognize_food(
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    predictor: FoodPredictor = Depends(get_predictor),
) -> RecognizeResponse:
    """
    Validate an uploaded dish image, run ML prediction, and look up the
    matching active food and per-100g nutrition record.
    """
    image_bytes = await validate_and_read_image(image, settings.max_upload_bytes)

    try:
        prediction = await predictor.predict(
            image_bytes=image_bytes,
            content_type=image.content_type or "image/jpeg",
        )
    except PredictorUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except PredictorInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    normalized_label = prediction.label.strip().lower()
    if normalized_label in {"", "unknown", "unsupported"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="This dish could not be matched to a supported NutriGoa food.",
        )

    food = get_active_food_by_label(db, normalized_label)
    if food is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Predicted dish '{normalized_label}' is not in the active supported food catalogue.",
        )

    is_low_confidence = prediction.confidence < settings.confidence_threshold
    # Never present uncertain nutrition figures as confirmed when below confidence threshold
    nutrition_out = (
        None
        if is_low_confidence or food.nutrition is None
        else NutritionOut.model_validate(food.nutrition)
    )

    return RecognizeResponse(
        food_id=food.food_id,
        food_name=food.food_name,
        model_label=food.model_label,
        category=food.category,
        description=food.description,
        preparation_description=food.preparation_description,
        confidence=prediction.confidence,
        low_confidence=is_low_confidence,
        nutrition=nutrition_out,
    )
