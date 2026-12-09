
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.schemas.recurring import RecurringBookingCreate
from app.services.recurring_service import create_recurring_bookings

router = APIRouter(
    prefix="/recurring-bookings",
    tags=["Recurring Bookings"],
)


@router.post("")
def create_recurring_bookings_endpoint(
    data: RecurringBookingCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_recurring_bookings(db, data)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
