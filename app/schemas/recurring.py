
from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class RecurringBookingCreate(BaseModel):
    member_id: int = Field(gt=0)
    court_id: int = Field(gt=0)
    start_time: datetime
    end_time: datetime
    occurrences: int = Field(ge=1, le=12)
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_booking_times(self):
        if self.start_time.utcoffset() is None:
            raise ValueError("start_time must include a timezone")

        if self.end_time.utcoffset() is None:
            raise ValueError("end_time must include a timezone")

        if self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time")

        return self
