import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.payment import PaymentStatus, PaymentMethod


class PaymentOut(BaseModel):
    id: uuid.UUID
    rental_id: uuid.UUID
    amount: float
    method: PaymentMethod
    status: PaymentStatus
    transaction_ref: Optional[str] = None
    paid_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PaymentCreate(BaseModel):
    method: PaymentMethod = PaymentMethod.mock
