from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.food import FoodOut, NutritionOut
from app.services.food_service import (
    get_active_food_by_id,
    get_nutrition_by_food_id,
    list_active_foods,
)

router = APIRouter(prefix="/api/foods", tags=["foods"])


@router.get("", response_model=List[FoodOut])
def get_foods(db: Session = Depends(get_db)) -> List[FoodOut]:
    """List all active supported foods."""
    foods = list_active_foods(db)
    return [FoodOut.model_validate(item) for item in foods]


@router.get("/{food_id}", response_model=FoodOut)
def get_food_detail(food_id: str, db: Session = Depends(get_db)) -> FoodOut:
    """Return a single active food record by food_id."""
    food = get_active_food_by_id(db, food_id)
    if food is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supported food '{food_id}' was not found.",
        )
    return FoodOut.model_validate(food)


@router.get("/{food_id}/nutrition", response_model=NutritionOut)
def get_food_nutrition(food_id: str, db: Session = Depends(get_db)) -> NutritionOut:
    """Return per-100g nutrition for an active food."""
    food = get_active_food_by_id(db, food_id)
    if food is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supported food '{food_id}' was not found.",
        )
    nutrition = get_nutrition_by_food_id(db, food_id)
    if nutrition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nutrition data for '{food_id}' is not available yet.",
        )
    return NutritionOut.model_validate(nutrition)
