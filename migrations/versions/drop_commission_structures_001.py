"""Drop retired commission_structures table and its 4 unused foreign-key columns."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "drop_commission_structures_001"
down_revision = "drop_retired_dead_tables_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("commission_company_agreements", "commission_structure_id")
    op.drop_column("users", "default_commission_structure_id")
    op.drop_column("branches", "commission_structure_id")
    op.drop_column("brokerages", "default_commission_structure_id")
    op.drop_table("commission_structures")


def downgrade() -> None:
    op.create_table(
        "commission_structures",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("brokerage_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("branch_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("user_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("transaction_types", sa.String(length=100), nullable=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "branch_id",
            sa.Integer(),
            sa.ForeignKey("branches.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "brokerage_percentage + branch_percentage + user_percentage = 100.00",
            name="ck_commission_structure_total_100",
        ),
        sa.CheckConstraint(
            "brokerage_percentage BETWEEN 0 AND 100 "
            "AND branch_percentage BETWEEN 0 AND 100 "
            "AND user_percentage BETWEEN 0 AND 100",
            name="ck_commission_structure_percentages_range",
        ),
        sa.CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_commission_structure_dates",
        ),
    )
    op.create_index(
        "ix_commission_structures_code",
        "commission_structures",
        ["code"],
        unique=True,
    )

    op.add_column(
        "brokerages",
        sa.Column(
            "default_commission_structure_id",
            sa.Integer(),
            sa.ForeignKey("commission_structures.id"),
            nullable=True,
        ),
    )
    op.add_column(
        "branches",
        sa.Column(
            "commission_structure_id",
            sa.Integer(),
            sa.ForeignKey("commission_structures.id"),
            nullable=True,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "default_commission_structure_id",
            sa.Integer(),
            sa.ForeignKey("commission_structures.id"),
            nullable=True,
        ),
    )
    op.add_column(
        "commission_company_agreements",
        sa.Column(
            "commission_structure_id",
            sa.Integer(),
            sa.ForeignKey("commission_structures.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
