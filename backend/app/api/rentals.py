import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.appliance import Appliance
from app.models.rental import Rental, RentalStatus
from app.models.user import User
from app.schemas.rental import RentalCreate, RentalOut

router = APIRouter(prefix="/api/rentals", tags=["Rentals"])


def calculate_total(price_per_day: float, start: date, end: date) -> float:
    days = (end - start).days
    if days < 1:
        days = 1
    return round(price_per_day * days, 2)


@router.post("", response_model=RentalOut, status_code=201)
def create_rental(
    payload: RentalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=400, detail="end_date must be after start_date")

    appliance = db.query(Appliance).filter(
        Appliance.id == payload.appliance_id,
        Appliance.is_active == True
    ).first()
    if not appliance:
        raise HTTPException(status_code=404, detail="Appliance not found")

    total = calculate_total(float(appliance.price_per_day), payload.start_date, payload.end_date)

    rental = Rental(
        user_id=current_user.id,
        appliance_id=payload.appliance_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        total_amount=total,
        status=RentalStatus.pending,
    )
    db.add(rental)
    db.commit()
    db.refresh(rental)
    return rental


@router.get("/my", response_model=list[RentalOut])
def my_rentals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Rental).filter(Rental.user_id == current_user.id).all()


@router.get("/{rental_id}", response_model=RentalOut)
def get_rental(
    rental_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rental = db.query(Rental).filter(Rental.id == rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    if str(rental.user_id) != str(current_user.id) and current_user.role.value not in ["admin", "warehouse_manager"]:
        raise HTTPException(status_code=403, detail="Access denied")
    return rental


@router.patch("/{rental_id}/return", response_model=RentalOut)
def return_rental(
    rental_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rental = db.query(Rental).filter(Rental.id == rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    if str(rental.user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")
    if rental.status not in [RentalStatus.active, RentalStatus.confirmed]:
        raise HTTPException(status_code=400, detail=f"Cannot return a rental with status '{rental.status}'")

    rental.status = RentalStatus.returned
    rental.actual_return_date = date.today()
    db.commit()
    db.refresh(rental)
    return rental


@router.patch("/{rental_id}/cancel", response_model=RentalOut)
def cancel_rental(
    rental_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rental = db.query(Rental).filter(Rental.id == rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental not found")
    if str(rental.user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")
    if rental.status not in [RentalStatus.pending, RentalStatus.confirmed]:
        raise HTTPException(status_code=400, detail=f"Cannot cancel a rental with status '{rental.status}'")

    rental.status = RentalStatus.cancelled
    db.commit()
    db.refresh(rental)
    return rental
