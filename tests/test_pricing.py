
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.models import Court
from app.services.pricing_service import calculate_booking_price


def test_peak_hour_price_is_calculated(db_session):
    court = db_session.scalar(select(Court))
    venue_tz = ZoneInfo("Asia/Kolkata")

    price = calculate_booking_price(
        db_session,
        court_id=court.id,
        start_time=datetime(2026, 12, 8, 19, 0, tzinfo=venue_tz),
        end_time=datetime(2026, 12, 8, 20, 0, tzinfo=venue_tz),
    )

    assert price == Decimal("200.00")


def test_booking_crossing_peak_boundary(db_session):
    court = db_session.scalar(select(Court))
    venue_tz = ZoneInfo("Asia/Kolkata")

    price = calculate_booking_price(
        db_session,
        court_id=court.id,
        start_time=datetime(2026, 12, 8, 17, 0, tzinfo=venue_tz),
        end_time=datetime(2026, 12, 8, 19, 0, tzinfo=venue_tz),
    )

    assert price == Decimal("300.00")
