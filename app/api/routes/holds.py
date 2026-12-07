
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.schemas.hold import HoldCreate, HoldResponse
from app.services.hold_service import create_hold, confirm_hold

router = APIRouter(prefix="/holds", tags=["Holds"])


@router.post(
    "",
    response_model=HoldResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_hold_endpoint(
    data: HoldCreate,
    db: Session = Depends(get_db),
) -> HoldResponse:
    try:
        reservation = create_hold(db, data)
        return HoldResponse.model_validate(reservation)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
@router.post(
    "/{reservation_id}/confirm",
    response_model=HoldResponse,
)
def confirm_hold_endpoint(
    reservation_id: int,
    
    db: Session = Depends(get_db),
) -> HoldResponse:
    try:
        reservation = confirm_hold(db, reservation_id)
        return HoldResponse.model_validate(reservation)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc