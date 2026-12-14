from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Food(Base):
    """Supported dish catalogue entry aligned with Database/schema.sql."""

    __tablename__ = "foods"

    food_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    food_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_label: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preparation_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utc_now)

    nutrition: Mapped[Optional["Nutrition"]] = relationship(
        "Nutrition",
        back_populates="food",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Nutrition(Base):
    """Per-100g nutrition record for a supported food."""

    __tablename__ = "nutrition"
    __table_args__ = (
        CheckConstraint("calories_kcal_per_100g >= 0", name="ck_nutrition_calories_nonneg"),
        CheckConstraint("protein_g_per_100g >= 0", name="ck_nutrition_protein_nonneg"),
        CheckConstraint("carbohydrates_g_per_100g >= 0", name="ck_nutrition_carbs_nonneg"),
        CheckConstraint("fat_g_per_100g >= 0", name="ck_nutrition_fat_nonneg"),
        CheckConstraint("fibre_g_per_100g >= 0", name="ck_nutrition_fibre_nonneg"),
    )

    nutrition_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    food_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("foods.food_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    calories_kcal_per_100g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    protein_g_per_100g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    carbohydrates_g_per_100g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    fat_g_per_100g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    fibre_g_per_100g: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    data_source: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_utc_now)

    food: Mapped["Food"] = relationship("Food", back_populates="nutrition")
