"""Add policy_rewrite_certificates table for per-policy COI tracking, renewal carryover, and delivery logs."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "policy_rewrite_certificates_001"
down_revision = "email_system_v2_seed_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "policy_rewrite_certificates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_customer_code", sa.String(length=6), nullable=False),
        sa.Column("quote_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=True),
        sa.Column(
            "certificate_kind",
            sa.String(length=32),
            nullable=False,
            server_default="commercial_liability",
        ),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="active",
        ),
        sa.Column("certificate_holder_id", sa.Integer(), nullable=True),
        sa.Column("certificate_holder_snapshot", sa.JSON(), nullable=True),
        sa.Column("additional_insured_id", sa.Integer(), nullable=True),
        sa.Column(
            "additional_insured_same_as_holder",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("additional_insured_snapshot", sa.JSON(), nullable=True),
        sa.Column("description_line1", sa.String(length=500), nullable=True),
        sa.Column("description_line2", sa.String(length=500), nullable=True),
        sa.Column("cancellation_notice_days", sa.String(length=16), nullable=True),
        sa.Column(
            "custom_coverages",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("broker_fax", sa.String(length=64), nullable=True),
        sa.Column("reissued_from_id", sa.Integer(), nullable=True),
        sa.Column("superseded_by_id", sa.Integer(), nullable=True),
        sa.Column("delivery_email", sa.String(length=255), nullable=True),
        sa.Column("delivery_method", sa.String(length=32), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("sent_by_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "issued_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("issued_by_user_id", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'superseded', 'cancelled', 'inactive')",
            name="ck_policy_rewrite_certificates_status",
        ),
        sa.CheckConstraint(
            "certificate_kind IN ('commercial_liability')",
            name="ck_policy_rewrite_certificates_kind",
        ),
        sa.ForeignKeyConstraint(
            ["additional_insured_id"],
            ["additional_interests.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["certificate_holder_id"],
            ["additional_interests.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["client_customer_code"],
            ["account.customer_code"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["issued_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["quote_id"],
            ["policy_rewrite_quotes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reissued_from_id"],
            ["policy_rewrite_certificates.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sent_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_id"],
            ["policy_rewrite_certificates.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_certificate_holder_id"),
        "policy_rewrite_certificates",
        ["certificate_holder_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_client_customer_code"),
        "policy_rewrite_certificates",
        ["client_customer_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_document_id"),
        "policy_rewrite_certificates",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_quote_id"),
        "policy_rewrite_certificates",
        ["quote_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_reissued_from_id"),
        "policy_rewrite_certificates",
        ["reissued_from_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_rewrite_certificates_status"),
        "policy_rewrite_certificates",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_status"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_reissued_from_id"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_quote_id"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_document_id"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_client_customer_code"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_index(
        op.f("ix_policy_rewrite_certificates_certificate_holder_id"),
        table_name="policy_rewrite_certificates",
    )
    op.drop_table("policy_rewrite_certificates")
