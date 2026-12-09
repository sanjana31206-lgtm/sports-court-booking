
from datetime import time
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class PricingRule(Base):
    __tablename__ = "pricing_rules"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    venue_id: Mapped[int] = mapped_column(
        ForeignKey("venues.id"),
        nullable=False,
        index=True,
    )

    rule_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    local_start_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    local_end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    price_per_hour: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )
