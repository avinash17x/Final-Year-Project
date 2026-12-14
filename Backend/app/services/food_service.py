from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.models.food import Food, Nutrition


def list_active_foods(db: Session) -> List[Food]:
    stmt = (
        select(Food)
        .options(joinedload(Food.nutrition))
        .where(Food.is_active.is_(True))
        .order_by(Food.food_id.asc())
    )
    return list(db.scalars(stmt).unique().all())


def get_active_food_by_id(db: Session, food_id: str) -> Optional[Food]:
    stmt = (
        select(Food)
        .options(joinedload(Food.nutrition))
        .where(Food.food_id == food_id, Food.is_active.is_(True))
    )
    return db.scalars(stmt).unique().first()


def get_active_food_by_label(db: Session, model_label: str) -> Optional[Food]:
    stmt = (
        select(Food)
        .options(joinedload(Food.nutrition))
        .where(Food.model_label == model_label, Food.is_active.is_(True))
    )
    return db.scalars(stmt).unique().first()


def get_nutrition_by_food_id(db: Session, food_id: str) -> Optional[Nutrition]:
    stmt = (
        select(Nutrition)
        .join(Food, Nutrition.food_id == Food.food_id)
        .where(Nutrition.food_id == food_id, Food.is_active.is_(True))
    )
    return db.scalars(stmt).first()
