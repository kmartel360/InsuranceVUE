"""Persist annual business kilometres for auto vehicles."""

from alembic import op
import sqlalchemy as sa

revision = "auto_business_km_001"
down_revision = "auto_driver_assignments_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "auto_vehicle",
        sa.Column("business_km", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )


def downgrade():
    op.drop_column("auto_vehicle", "business_km")
