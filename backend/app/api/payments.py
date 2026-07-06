import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.payment import Payment, PaymentStatus
from app.models.rental import Rental, RentalStatus
from app.models.user import User
from app.schemas.payment import PaymentOut, PaymentCreate

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.post("/{rental_id}", response_model=PaymentOut, status_code=201)
def make_payment(
    rental_id: str,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rental = db.query(Rental).filter(Rental.id == rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    if str(rental.user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")

    existing = db.query(Payment).filter(
        Payment.rental_id == rental_id,
        Payment.status == PaymentStatus.success
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Payment already completed for this rental")

    # Simulated/mock payment — always succeeds
    payment = Payment(
        rental_id=rental.id,
        amount=rental.total_amount,
        method=payload.method,
        status=PaymentStatus.success,
        transaction_ref=f"MOCK-{uuid.uuid4().hex[:12].upper()}",
        paid_at=datetime.utcnow(),
    )
    db.add(payment)

    # Confirm the rental after successful payment
    rental.status = RentalStatus.confirmed
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/{rental_id}", response_model=PaymentOut)
def get_payment(
    rental_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rental = db.query(Rental).filter(Rental.id == rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    if str(rental.user_id) != str(current_user.id) and current_user.role.value != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    payment = db.query(Payment).filter(Payment.rental_id == rental_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="No payment found for this rental")
    return payment
