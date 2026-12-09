
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Court, PricingRule, Venue


def calculate_booking_price(
    db: Session,
    court_id: int,
    start_time: datetime,
    end_time: datetime,
) -> Decimal:
    """Calculate the total price using the venue's local daily rates."""

    if start_time.tzinfo is None or end_time.tzinfo is None:
        raise ValueError("Booking times must include a timezone")

    start_utc = start_time.astimezone(timezone.utc)
    end_utc = end_time.astimezone(timezone.utc)

    if start_utc >= end_utc:
        raise ValueError("end_time must be after start_time")

    venue_data = db.execute(
        select(Venue.timezone)
        .join(Court, Court.venue_id == Venue.id)
        .where(Court.id == court_id)
    ).scalar_one_or_none()

    if venue_data is None:
        raise ValueError("Court not found")

    try:
        venue_tz = ZoneInfo(venue_data)
    except (ZoneInfoNotFoundError, TypeError) as exc:
        raise ValueError("Venue has an invalid timezone") from exc

    rules = list(
        db.scalars(
            select(PricingRule)
            .where(PricingRule.venue_id == db.scalar(
                select(Court.venue_id).where(Court.id == court_id)
            ))
            .order_by(PricingRule.local_start_time)
        )
    )

    if not rules:
        raise ValueError("No pricing rules configured for this venue")

    # Collect every local pricing boundary within the booking interval.
    local_start_date = start_utc.astimezone(venue_tz).date()
    local_end_date = end_utc.astimezone(venue_tz).date()

    boundaries = {start_utc, end_utc}
    day = local_start_date - timedelta(days=1)

    while day <= local_end_date + timedelta(days=1):
        for rule in rules:
            rule_start = rule.local_start_time
            rule_end = rule.local_end_time

            start_local = datetime.combine(
                day, start_local_time(rule_start), tzinfo=venue_tz
            )

            end_day = day
            if rule_end <= rule_start:
                end_day += timedelta(days=1)

            end_local = datetime.combine(
                end_day, rule_end, tzinfo=venue_tz
            )

            for boundary in (start_local, end_local):
                boundary_utc = boundary.astimezone(timezone.utc)
                if start_utc < boundary_utc < end_utc:
                    boundaries.add(boundary_utc)

        day += timedelta(days=1)

    ordered = sorted(boundaries)
    total = Decimal("0")

    for segment_start, segment_end in zip(ordered, ordered[1:]):
        midpoint = segment_start + (segment_end - segment_start) / 2
        local_time = midpoint.astimezone(venue_tz).time().replace(tzinfo=None)

        matching = []
        for rule in rules:
            rule_start = rule.local_start_time
            rule_end = rule.local_end_time

            if rule_start == rule_end:
                matches = True  # Equal start/end means a full-day rule.
            elif rule_start < rule_end:
                matches = rule_start <= local_time < rule_end
            else:
                matches = local_time >= rule_start or local_time < rule_end

            if matches:
                matching.append(rule)

        if len(matching) != 1:
            raise ValueError(
                "Pricing rules must cover the entire booking without overlaps"
            )

        seconds = Decimal(str((segment_end - segment_start).total_seconds()))
        hours = seconds / Decimal("3600")
        total += hours * matching[0].price_per_hour

    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def start_local_time(value: time) -> time:
    return value.replace(tzinfo=None)
