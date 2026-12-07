
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.services.hold_service import cancel_booking

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post("/{reservation_id}/cancel")
def cancel_booking_endpoint(
    reservation_id: int,
    db: Session = Depends(get_db),
):
    try:
        return cancel_booking(db, reservation_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
