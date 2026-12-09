from datetime import time
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal, engine
from app.main import app
from app.db.dependencies import get_db
from app.models import Court, Member,PricingRule, RecurringSeries,Reservation, Venue


@pytest.fixture
def db_session():
    if engine.url.database != "sports_booking_test":
        pytest.fail(
            "Tests must use the sports_booking_test database."
        )

    db = SessionLocal()

    try:
        # Clean only the dedicated test database.
        db.query(Reservation).delete()
        db.query(RecurringSeries).delete()
        db.query(PricingRule).delete()
        db.query(Court).delete()
        db.query(Venue).delete()
        db.query(Member).delete()
        db.commit()

        member = Member(
            name="Test Member",
            email="test-member@example.com",
        )
        venue = Venue(
            name="Test Sports Club",
            address="Patna, Bihar",
        )
        db.add_all([member, venue])
        db.flush()
        
        db.add_all([
            PricingRule(
                venue_id=venue.id,
                rule_name="Off-peak",
                local_start_time=time(0, 0),
                local_end_time=time(18, 0),
                price_per_hour=Decimal("100.00"),
            ),
            PricingRule(
                venue_id=venue.id,
                rule_name="Peak",
                local_start_time=time(18, 0),
                local_end_time=time(0, 0),
                price_per_hour=Decimal("200.00"),
            ),
        ])

        court = Court(
            name="Test Badminton Court",
            sport_type="Badminton",
            venue_id=venue.id,
        )
        db.add(court)
        db.commit()

        yield db

    finally:
        db.rollback()
        db.query(Reservation).delete()
        db.query(RecurringSeries).delete()
        db.query(PricingRule).delete()
        db.query(Court).delete()
        db.query(Venue).delete()
        db.query(Member).delete()
        db.commit()
        db.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
