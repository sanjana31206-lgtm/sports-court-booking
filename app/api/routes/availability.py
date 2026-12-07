
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select, func
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.models import Court, Reservation

router = APIRouter(prefix="/courts", tags=["Availability"])


@router.get("/{court_id}/availability")
def check_availability(
    court_id: int,
    start_time: datetime = Query(...),
    end_time: datetime = Query(...),
    db: Session = Depends(get_db),
):
    if start_time.utcoffset() is None or end_time.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="start_time and end_time must include a timezone",
        )

    if start_time >= end_time:
        raise HTTPException(
            status_code=422,
            detail="start_time must be earlier than end_time",
        )

    court = db.get(Court, court_id)
    if court is None:
        raise HTTPException(status_code=404, detail="Court not found")

    now = db.scalar(select(func.clock_timestamp()))

    conflict = db.scalar(
        select(Reservation.id).where(
            Reservation.court_id == court_id,
            Reservation.start_time < end_time,
            Reservation.end_time > start_time,
            or_(
                Reservation.status == "CONFIRMED",
                (
                    (Reservation.status == "HELD")
                    & (Reservation.hold_expires_at > now)
                ),
            ),
        ).limit(1)
    )

    return {
        "court_id": court_id,
        "start_time": start_time,
        "end_time": end_time,
        "available": conflict is None,
    }
