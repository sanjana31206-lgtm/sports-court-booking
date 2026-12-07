
"""add reservation overlap constraint

Revision ID: efc0523b7233
Revises: 799b447d89b6
"""

from alembic import op


revision = "efc0523b7233"
down_revision = "799b447d89b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Prevent overlapping active reservations for the same court."""

    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.execute(
        """
        ALTER TABLE reservations
        ADD CONSTRAINT reservations_no_active_overlap
        EXCLUDE USING gist (
            court_id WITH =,
            tstzrange(start_time, end_time, '[)') WITH &&
        )
        WHERE (status IN ('HELD', 'CONFIRMED'))
        """
    )


def downgrade() -> None:
    """Remove the reservation overlap constraint."""

    op.execute(
        """
        ALTER TABLE reservations
        DROP CONSTRAINT IF EXISTS reservations_no_active_overlap
        """
    )
