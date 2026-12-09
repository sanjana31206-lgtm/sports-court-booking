
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.services.pricing_service import calculate_booking_price

from app.models import Court, Member, Reservation
from app.schemas.hold import HoldCreate


HOLD_DURATION_MINUTES = 5
MAX_ACTIVE_BOOKINGS = 3


def create_hold(db: Session, data: HoldCreate) -> Reservation:
    try:
        # Use PostgreSQL time as the source of truth.
        now = db.scalar(select(func.now()))

        # 1. Lock member first.
        # This serializes simultaneous hold requests for one member.
        member = db.scalar(
            select(Member)
            .where(Member.id == data.member_id)
            .with_for_update()
        )

        if member is None:
            raise ValueError("Member not found")

        # 2. Lock court second.
        court = db.scalar(
            select(Court)
            .where(Court.id == data.court_id)
            .with_for_update()
        )

        if court is None:
            raise ValueError("Court not found")

        # 3. Expire old holds for this court.
        # The database constraint still treats HELD rows as active,
        # so expired holds must be changed to EXPIRED.
        db.execute(
            update(Reservation)
            .where(
                Reservation.court_id == data.court_id,
                Reservation.status == "HELD",
                Reservation.hold_expires_at <= func.now(),
            )
            .values(status="EXPIRED")
        )

        # 4. Enforce the member's active future booking limit.
        active_count = db.scalar(
            select(func.count(Reservation.id)).where(
                Reservation.member_id == data.member_id,
                Reservation.start_time > now,
                (
                    (Reservation.status == "CONFIRMED")
                    | (
                        (Reservation.status == "HELD")
                        & (Reservation.hold_expires_at > now)
                    )
                ),
            )
        )

        if active_count >= MAX_ACTIVE_BOOKINGS:
            raise ValueError(
                "Member cannot have more than 3 active future bookings"
            )

        # 5. Check whether the requested court slot overlaps.
        overlap_query = select(Reservation.id).where(
            Reservation.court_id == data.court_id,
            Reservation.start_time < data.end_time,
            Reservation.end_time > data.start_time,
            Reservation.status.in_(["HELD", "CONFIRMED"]),
        )

        if db.scalar(overlap_query) is not None:
            raise ValueError(
                "This court is not available for the selected time"
            )
        
        price = calculate_booking_price(
            db,
            data.court_id,
            data.start_time,
            data.end_time,
        )

        # 6. Create the temporary hold.
        reservation = Reservation(
            member_id=data.member_id,
            court_id=data.court_id,
            start_time=data.start_time,
            end_time=data.end_time,
            status="HELD",
            hold_expires_at=(
                now + timedelta(minutes=HOLD_DURATION_MINUTES)
            ),
            price=price,
        )

        db.add(reservation)
        db.flush()

        # Commit the hold and expiry cleanup atomically.
        db.commit()
        db.refresh(reservation)

        return reservation

    except ValueError:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()
        raise ValueError(
            "This court is not available for the selected time"
        ) from exc

    except Exception:
        db.rollback()
        raise


def confirm_hold(db: Session, reservation_id: int) -> Reservation:
    try:
        # Read IDs first so we can follow the required lock order.
        initial_reservation = db.scalar(
            select(Reservation).where(
                Reservation.id == reservation_id
            )
        )

        if initial_reservation is None:
            raise ValueError("Hold not found")

        # Lock order: member -> court -> reservation.
        member = db.scalar(
            select(Member)
            .where(Member.id == initial_reservation.member_id)
            .with_for_update()
        )

        if member is None:
            raise ValueError("Member not found")

        court = db.scalar(
            select(Court)
            .where(Court.id == initial_reservation.court_id)
            .with_for_update()
        )

        if court is None:
            raise ValueError("Court not found")

        # Re-read and lock the reservation after acquiring parent locks.
        reservation = db.scalar(
            select(Reservation)
            .where(Reservation.id == reservation_id)
            .with_for_update()
        )

        if reservation is None:
            raise ValueError("Hold not found")

        # Retrying confirmation must not create another booking.
        if reservation.status == "CONFIRMED":
            db.commit()
            return reservation

        if reservation.status != "HELD":
            raise ValueError(
                f"Cannot confirm a hold with status {reservation.status}"
            )

        # Use the actual PostgreSQL clock, not transaction-start time.
        now = db.scalar(select(func.clock_timestamp()))

        if (
            reservation.hold_expires_at is None
            or reservation.hold_expires_at <= now
        ):
            reservation.status = "EXPIRED"
            db.commit()
            raise ValueError("Hold has expired")

        reservation.status = "CONFIRMED"
        reservation.hold_expires_at = None

        db.commit()
        db.refresh(reservation)

        return reservation

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

def cancel_booking(db: Session, reservation_id: int) -> dict:
    try:
        # Read the reservation to determine the lock order.
        initial = db.scalar(
            select(Reservation).where(
                Reservation.id == reservation_id
            )
        )

        if initial is None:
            raise ValueError("Booking not found")

        # Lock order: member -> court -> reservation.
        member = db.scalar(
            select(Member)
            .where(Member.id == initial.member_id)
            .with_for_update()
        )
        if member is None:
            raise ValueError("Member not found")

        court = db.scalar(
            select(Court)
            .where(Court.id == initial.court_id)
            .with_for_update()
        )
        if court is None:
            raise ValueError("Court not found")

        booking = db.scalar(
            select(Reservation)
            .where(Reservation.id == reservation_id)
            .with_for_update()
        )
        if booking is None:
            raise ValueError("Booking not found")

        if booking.status != "CONFIRMED":
            raise ValueError(
                "Only confirmed bookings can be cancelled"
            )

        now = db.scalar(select(func.clock_timestamp()))

        if booking.start_time <= now:
            raise ValueError(
                "A booking that has already started cannot be cancelled"
            )

        refund_eligible = (
            booking.start_time - now >= timedelta(hours=24)
        )

        booking.status = "CANCELLED"
        db.commit()

        return {
            "booking_id": booking.id,
            "status": booking.status,
            "refund_eligible": refund_eligible,
            "message": (
                "Full refund eligible"
                if refund_eligible
                else "No refund: cancellation is less than 24 hours before start"
            ),
        }

    except Exception:
        db.rollback()
        raise

