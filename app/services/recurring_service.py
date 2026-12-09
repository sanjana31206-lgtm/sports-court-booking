
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Court,
    Member,
    RecurringSeries,
    Reservation,
    Venue,
)
from app.schemas.recurring import RecurringBookingCreate
from app.services.hold_service import MAX_ACTIVE_BOOKINGS
from app.services.pricing_service import calculate_booking_price


def create_recurring_bookings(
    db: Session,
    data: RecurringBookingCreate,
) -> dict:
    try:
        member = db.scalar(
            select(Member)
            .where(Member.id == data.member_id)
            .with_for_update()
        )
        if member is None:
            raise ValueError("Member not found")

        court = db.scalar(
            select(Court)
            .where(Court.id == data.court_id)
            .with_for_update()
        )
        if court is None:
            raise ValueError("Court not found")

        venue = db.get(Venue, court.venue_id)
        if venue is None:
            raise ValueError("Venue not found")

        try:
            venue_tz = ZoneInfo(venue.timezone)
            requested_tz = ZoneInfo(data.timezone)
        except (ZoneInfoNotFoundError, TypeError) as exc:
            raise ValueError("Invalid venue or request timezone") from exc

        if requested_tz.key != venue_tz.key:
            raise ValueError(
                "timezone must match the venue timezone"
            )

        if (
            data.start_time.astimezone(timezone.utc)
            >= data.end_time.astimezone(timezone.utc)
        ):
            raise ValueError("end_time must be after start_time")

        local_start = data.start_time.astimezone(venue_tz)
        local_end = data.end_time.astimezone(venue_tz)

        if local_end.replace(tzinfo=None) <= local_start.replace(tzinfo=None):
            raise ValueError("Invalid local booking time range")

        now = db.scalar(select(func.clock_timestamp()))

        db.execute(
            update(Reservation)
            .where(
                Reservation.court_id == data.court_id,
                Reservation.status == "HELD",
                Reservation.hold_expires_at <= now,
            )
            .values(status="EXPIRED")
        )

        series = RecurringSeries(
            member_id=data.member_id,
            court_id=data.court_id,
            start_time=data.start_time,
            end_time=data.end_time,
            timezone=venue.timezone,
            interval_weeks=1,
            status="ACTIVE",
        )
        db.add(series)
        db.flush()

        created = []
        skipped = []

        for week in range(data.occurrences):
            start_naive = (
                local_start.replace(tzinfo=None)
                + timedelta(weeks=week)
            )
            end_naive = (
                local_end.replace(tzinfo=None)
                + timedelta(weeks=week)
            )

            occurrence_start = start_naive.replace(tzinfo=venue_tz)
            occurrence_end = end_naive.replace(tzinfo=venue_tz)

            start_utc = occurrence_start.astimezone(timezone.utc)
            end_utc = occurrence_end.astimezone(timezone.utc)

            if start_utc <= now:
                skipped.append({
                    "occurrence": week + 1,
                    "reason": "Booking must be in the future",
                })
                continue

            if start_utc >= end_utc:
                skipped.append({
                    "occurrence": week + 1,
                    "reason": "Invalid occurrence time range",
                })
                continue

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
                skipped.append({
                    "occurrence": week + 1,
                    "reason": "Member active booking limit reached",
                })
                continue

            overlap = db.scalar(
                select(Reservation.id).where(
                    Reservation.court_id == data.court_id,
                    Reservation.start_time < end_utc,
                    Reservation.end_time > start_utc,
                    Reservation.status.in_(["HELD", "CONFIRMED"]),
                ).limit(1)
            )

            if overlap is not None:
                skipped.append({
                    "occurrence": week + 1,
                    "reason": "Court slot is already booked",
                })
                continue

            price = calculate_booking_price(
                db,
                data.court_id,
                occurrence_start,
                occurrence_end,
            )

            reservation = Reservation(
                member_id=data.member_id,
                court_id=data.court_id,
                start_time=start_utc,
                end_time=end_utc,
                status="CONFIRMED",
                price=price,
                hold_expires_at=None,
                recurring_series_id=series.id,
            )
            db.add(reservation)
            db.flush()

            created.append({
                "booking_id": reservation.id,
                "occurrence": week + 1,
                "start_time": occurrence_start.isoformat(),
                "end_time": occurrence_end.isoformat(),
                "price": str(price),
                "status": reservation.status,
            })

        if not created:
            raise ValueError(
                "No recurring bookings could be created"
            )

        db.commit()

        return {
            "series_id": series.id,
            "status": series.status,
            "created_count": len(created),
            "skipped_count": len(skipped),
            "created_bookings": created,
            "skipped_occurrences": skipped,
        }

    except ValueError:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()
        raise ValueError(
            "A recurring booking conflicts with an existing reservation"
        ) from exc

    except Exception:
        db.rollback()
        raise
