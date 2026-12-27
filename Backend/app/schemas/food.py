from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, StrictBool


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    version: str
    ml_mode: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str
    tables_ready: bool
    missing_tables: List[str] = Field(default_factory=list)
    active_foods_count: int = 0


class NutritionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    calories_kcal_per_100g: float = Field(ge=0)
    protein_g_per_100g: float = Field(ge=0)
    carbohydrates_g_per_100g: float = Field(ge=0)
    fat_g_per_100g: float = Field(ge=0)
    fibre_g_per_100g: float = Field(ge=0)
    data_source: Optional[str] = None
    source_url: Optional[str] = None


class FoodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    food_id: str
    food_name: str
    model_label: str
    category: str
    description: Optional[str] = None
    preparation_description: Optional[str] = None
    is_active: bool = True
    nutrition: Optional[NutritionOut] = None


class PredictionResult(BaseModel):
    """Contract returned by the ImageProcessing ML prediction service."""

    label: str
    confidence: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    # Optional for compatibility with earlier label/confidence-only providers.
    decision: Optional[Literal["candidate", "low_confidence", "unsupported_food"]] = None
    low_confidence: Optional[StrictBool] = None


class RecognizeResponse(BaseModel):
    food_id: str
    food_name: str
    model_label: str
    category: str
    description: Optional[str] = None
    preparation_description: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0)
    low_confidence: bool = False
    decision: Literal["candidate", "low_confidence"] = "candidate"
    nutrition: Optional[NutritionOut] = None
