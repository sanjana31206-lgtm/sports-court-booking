# Sports Court Booking API

A backend API for managing sports court reservations using FastAPI, PostgreSQL, SQLAlchemy, and Alembic.

## Features

- Create temporary court booking holds.
- Confirm holds before they expire.
- Prevent overlapping active reservations using a PostgreSQL exclusion constraint.
- Limit members to three active future bookings.
- Check court availability for a selected time range.
- Cancel confirmed future bookings and report refund eligibility based on the 24-hour policy.
- Manage database schema with Alembic migrations.

## Technology Stack

- Python 3.11
- FastAPI
- SQLAlchemy 2
- PostgreSQL 15
- Alembic
- Pytest
- Docker Compose

## Setup

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Configure `DATABASE_URL` in `.env`.
5. Start PostgreSQL using Docker Compose.
6. Apply database migrations:

   ```powershell
   alembic upgrade head
   ```

7. Start the API:

   ```powershell
   uvicorn app.main:app --reload
   ```

8. Open `http://127.0.0.1:8000/docs`.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/holds` | Create a temporary hold |
| POST | `/holds/{reservation_id}/confirm` | Confirm a hold |
| POST | `/bookings/{reservation_id}/cancel` | Cancel a confirmed booking |
| GET | `/courts/{court_id}/availability` | Check court availability |
| GET | `/` | API health check |

## Tests

Run:

```powershell
python -m pytest -v
```

Use the dedicated `sports_booking_test` database for tests, not the development database.

## Scope and Limitations

Temporary holds, confirmation, overlap protection, cancellation, and availability endpoints are implemented and have automated test coverage.

Weekly recurring bookings, peak/off-peak pricing, and staff utilization reporting still need implementation and verification.

Cancellation reports refund eligibility; it does not process an actual payment refund.

