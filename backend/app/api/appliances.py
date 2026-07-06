from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.appliance import Appliance, Category
from app.models.user import User, UserRole
from app.schemas.appliance import ApplianceOut, ApplianceCreate, CategoryOut

router = APIRouter(prefix="/api/appliances", tags=["Appliances"])


@router.get("/categories", response_model=list[CategoryOut])
def get_categories(db: Session = Depends(get_db)):
    return db.query(Category).all()


@router.get("", response_model=list[ApplianceOut])
def list_appliances(
    search: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Appliance).filter(Appliance.is_active == True)
    if search:
        query = query.filter(Appliance.name.ilike(f"%{search}%"))
    if category_id:
        query = query.filter(Appliance.category_id == category_id)
    if min_price is not None:
        query = query.filter(Appliance.price_per_day >= min_price)
    if max_price is not None:
        query = query.filter(Appliance.price_per_day <= max_price)
    return query.all()


@router.get("/{appliance_id}", response_model=ApplianceOut)
def get_appliance(appliance_id: str, db: Session = Depends(get_db)):
    appliance = db.query(Appliance).filter(
        Appliance.id == appliance_id,
        Appliance.is_active == True
    ).first()
    if not appliance:
        raise HTTPException(status_code=404, detail="Appliance not found")
    return appliance


@router.post("", response_model=ApplianceOut, status_code=201)
def create_appliance(
    payload: ApplianceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
):
    appliance = Appliance(**payload.model_dump())
    db.add(appliance)
    db.commit()
    db.refresh(appliance)
    return appliance


@router.delete("/{appliance_id}", status_code=204)
def delete_appliance(
    appliance_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
):
    appliance = db.query(Appliance).filter(Appliance.id == appliance_id).first()
    if not appliance:
        raise HTTPException(status_code=404, detail="Appliance not found")
    appliance.is_active = False   # soft delete
    db.commit()
