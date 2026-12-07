
import pytest
from datetime import datetime, timedelta, timezone
from pydantic import ValidationError

from app.schemas.hold import HoldCreate


def test_valid_hold_request():
    start = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    end = start + timedelta(hours=1)

    hold = HoldCreate(
        member_id=1,
        court_id=1,
        start_time=start,
        end_time=end,
    )

    assert hold.start_time < hold.end_time


def test_rejects_end_time_before_start_time():
    start = datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc)
    end = start - timedelta(hours=1)

    with pytest.raises(ValidationError):
        HoldCreate(
            member_id=1,
            court_id=1,
            start_time=start,
            end_time=end,
        )


def test_rejects_datetime_without_timezone():
    with pytest.raises(ValidationError):
        HoldCreate(
            member_id=1,
            court_id=1,
            start_time=datetime(2026, 12, 1, 10, 0),
            end_time=datetime(2026, 12, 1, 11, 0),
        )
