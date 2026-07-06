import uuid
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel
from app.models.rental import RentalStatus


class RentalCreate(BaseModel):
    appliance_id: uuid.UUID
    start_date: date
    end_date: date


class RentalOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    appliance_id: uuid.UUID
    warehouse_id: Optional[uuid.UUID] = None
    status: RentalStatus
    start_date: date
    end_date: date
    actual_return_date: Optional[date] = None
    total_amount: float
    created_at: datetime

    class Config:
        from_attributes = True
