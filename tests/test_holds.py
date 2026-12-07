
from datetime import datetime, timedelta, timezone

from app.models import Court, Member


def future_slot():
    start = datetime(2030, 12, 10, 10, 0, tzinfo=timezone.utc)
    end = start + timedelta(hours=1)
    return start.isoformat(), end.isoformat()


def make_payload(db_session):
    member = db_session.query(Member).filter_by(
        email="test-member@example.com"
    ).one()

    court = db_session.query(Court).filter_by(
        name="Test Badminton Court"
    ).one()

    start, end = future_slot()

    return {
        "member_id": member.id,
        "court_id": court.id,
        "start_time": start,
        "end_time": end,
    }


def test_create_hold_successfully(client, db_session):
    payload = make_payload(db_session)

    response = client.post("/holds", json=payload)

    assert response.status_code == 201, response.text

    body = response.json()
    assert body["member_id"] == payload["member_id"]
    assert body["court_id"] == payload["court_id"]
    assert body["status"] == "HELD"
    assert body["hold_expires_at"] is not None


def test_reject_overlapping_hold(client, db_session):
    payload = make_payload(db_session)

    first_response = client.post("/holds", json=payload)
    second_response = client.post("/holds", json=payload)

    assert first_response.status_code == 201, first_response.text
    assert second_response.status_code == 409
    assert "not available" in second_response.json()["detail"].lower()


def test_confirm_hold_is_idempotent(client, db_session):
    payload = make_payload(db_session)

    create_response = client.post("/holds", json=payload)
    assert create_response.status_code == 201, create_response.text

    hold_id = create_response.json()["id"]

    first_confirm = client.post(f"/holds/{hold_id}/confirm")
    second_confirm = client.post(f"/holds/{hold_id}/confirm")

    assert first_confirm.status_code == 200, first_confirm.text
    assert second_confirm.status_code == 200, second_confirm.text
    assert first_confirm.json()["id"] == hold_id
    assert second_confirm.json()["id"] == hold_id
    assert first_confirm.json()["status"] == "CONFIRMED"
    assert second_confirm.json()["status"] == "CONFIRMED"

def test_cancel_confirmed_booking_is_refund_eligible(client, db_session):
    payload = make_payload(db_session)

    created = client.post("/holds", json=payload)
    assert created.status_code == 201, created.text

    booking_id = created.json()["id"]

    confirmed = client.post(f"/holds/{booking_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text

    cancelled = client.post(f"/bookings/{booking_id}/cancel")
    assert cancelled.status_code == 200, cancelled.text

    body = cancelled.json()
    assert body["booking_id"] == booking_id
    assert body["status"] == "CANCELLED"
    assert body["refund_eligible"] is True


def test_availability_returns_true_for_free_slot(client, db_session):
    payload = make_payload(db_session)

    response = client.get(
        f"/courts/{payload['court_id']}/availability",
        params={
            "start_time": payload["start_time"],
            "end_time": payload["end_time"],
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["available"] is True


def test_availability_returns_false_for_held_slot(client, db_session):
    payload = make_payload(db_session)

    created = client.post("/holds", json=payload)
    assert created.status_code == 201, created.text

    response = client.get(
        f"/courts/{payload['court_id']}/availability",
        params={
            "start_time": payload["start_time"],
            "end_time": payload["end_time"],
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["available"] is False

