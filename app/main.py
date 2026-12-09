
from fastapi import FastAPI
from app.api.routes.availability import router as availability_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.holds import router as holds_router
from app.api.routes.recurring import router as recurring_router

app = FastAPI(
    title="Sports Court Booking API",
    description="API for managing sports court reservations",
    version="0.1.0",
)

app.include_router(holds_router)
app.include_router(bookings_router)
app.include_router(availability_router)
app.include_router(recurring_router)

@app.get("/")
def root():
    return {"message": "Sports Court Booking API is running"}
