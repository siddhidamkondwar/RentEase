import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None

    class Config:
        from_attributes = True


class ApplianceOut(BaseModel):
    id: uuid.UUID
    category_id: Optional[uuid.UUID] = None
    name: str
    brand: Optional[str] = None
    description: Optional[str] = None
    price_per_day: float
    deposit_amount: float
    image_url: Optional[str] = None
    is_active: bool
    avg_rating: float
    created_at: datetime

    class Config:
        from_attributes = True


class ApplianceCreate(BaseModel):
    category_id: Optional[uuid.UUID] = None
    name: str
    brand: Optional[str] = None
    description: Optional[str] = None
    price_per_day: float
    deposit_amount: float = 0
    image_url: Optional[str] = None
