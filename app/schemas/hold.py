
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HoldCreate(BaseModel):
    member_id: int = Field(gt=0)
    court_id: int = Field(gt=0)
    start_time: datetime
    end_time: datetime

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time")

        if self.start_time.utcoffset() is None:
            raise ValueError("start_time must include a timezone")

        if self.end_time.utcoffset() is None:
            raise ValueError("end_time must include a timezone")

        return self


class HoldResponse(BaseModel):
    id: int
    member_id: int
    court_id: int
    start_time: datetime
    end_time: datetime
    status: str
    hold_expires_at: datetime | None
    price: float

    model_config = ConfigDict(from_attributes=True)
