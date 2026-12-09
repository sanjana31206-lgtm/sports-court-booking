
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.db.dependencies import get_db
from app.models import Member, Court


def test_recurring_booking_creates_weekly_occurrences(db_session):
    member = db_session.scalar(select(Member).limit(1))
    court = db_session.scalar(select(Court).limit(1))

    assert member is not None, "Test member was not created"
    assert court is not None, "Test court was not created"

    venue_tz = ZoneInfo("Asia/Kolkata")
    start = (
        datetime.now(venue_tz).replace(
            hour=10, minute=0, second=0, microsecond=0
        )
        + timedelta(days=2)
    )
    end = start + timedelta(hours=1)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        client = TestClient(app)
        response = client.post(
            "/recurring-bookings",
            json={
                "member_id": member.id,
                "court_id": court.id,
                "start_time": start.isoformat(),
                "end_time": end.isoformat(),
                "occurrences": 2,
                "timezone": "Asia/Kolkata",
            },
        )

        assert response.status_code == 200, response.text

        result = response.json()
        assert result["created_count"] >= 1
        assert "series_id" in result
        assert "skipped_occurrences" in result

    finally:
        app.dependency_overrides.pop(get_db, None)
