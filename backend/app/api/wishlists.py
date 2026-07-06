from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.wishlist import Wishlist
from app.models.appliance import Appliance
from app.models.user import User
from app.schemas.appliance import ApplianceOut

router = APIRouter(prefix="/api/wishlist", tags=["Wishlist"])


@router.get("", response_model=list[ApplianceOut])
def get_wishlist(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = db.query(Wishlist).filter(Wishlist.user_id == current_user.id).all()
    appliance_ids = [item.appliance_id for item in items]
    return db.query(Appliance).filter(Appliance.id.in_(appliance_ids)).all()


@router.post("/{appliance_id}", status_code=201)
def add_to_wishlist(
    appliance_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appliance = db.query(Appliance).filter(Appliance.id == appliance_id).first()
    if not appliance:
        raise HTTPException(status_code=404, detail="Appliance not found")

    existing = db.query(Wishlist).filter(
        Wishlist.user_id == current_user.id,
        Wishlist.appliance_id == appliance_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Already in wishlist")

    item = Wishlist(user_id=current_user.id, appliance_id=appliance_id)
    db.add(item)
    db.commit()
    return {"message": "Added to wishlist"}


@router.delete("/{appliance_id}", status_code=200)
def remove_from_wishlist(
    appliance_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(Wishlist).filter(
        Wishlist.user_id == current_user.id,
        Wishlist.appliance_id == appliance_id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not in wishlist")
    db.delete(item)
    db.commit()
    return {"message": "Removed from wishlist"}
