"""Add per-insurer auto_carrier_offering matrix table and backfill existing matching carriers."""

import sqlalchemy as sa
from alembic import op

from app.services.catalog.auto_offerings_presets import get_carrier_preset

revision = "auto_carrier_offerings_001"
down_revision = "buffer_gemini_social_001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "auto_carrier_offering",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "insurance_company_id",
            sa.Integer(),
            sa.ForeignKey("insurance_company.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("jurisdiction", sa.String(length=8), nullable=False, server_default="ON"),
        sa.Column(
            "product",
            sa.String(length=64),
            nullable=False,
            server_default="private_passenger_auto",
        ),
        sa.Column(
            "market_segment",
            sa.String(length=32),
            nullable=False,
            server_default="standard",
        ),
        sa.Column("policy_terms_months", sa.JSON(), nullable=False),
        sa.Column(
            "ab_scope",
            sa.String(length=32),
            nullable=False,
            server_default="unverified",
        ),
        sa.Column(
            "ab_death_funeral_coupled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("offerings", sa.JSON(), nullable=False),
        sa.Column("bundles", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_auto_carrier_offering_insurance_company_id",
        "auto_carrier_offering",
        ["insurance_company_id"],
        unique=True,
    )

    # Backfill verified manual matrices only for matching companies already present in the DB.
    conn = op.get_bind()
    company_tbl = sa.table(
        "insurance_company",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
    )
    offering_tbl = sa.table(
        "auto_carrier_offering",
        sa.column("insurance_company_id", sa.Integer),
        sa.column("schema_version", sa.Integer),
        sa.column("jurisdiction", sa.String),
        sa.column("product", sa.String),
        sa.column("market_segment", sa.String),
        sa.column("policy_terms_months", sa.JSON),
        sa.column("ab_scope", sa.String),
        sa.column("ab_death_funeral_coupled", sa.Boolean),
        sa.column("offerings", sa.JSON),
        sa.column("bundles", sa.JSON),
        sa.column("notes", sa.Text),
        sa.column("updated_by", sa.String),
    )

    companies = conn.execute(sa.select(company_tbl.c.id, company_tbl.c.name)).fetchall()
    for company_id, company_name in companies:
        preset = get_carrier_preset(company_name)
        if preset is None:
            continue
        conn.execute(
            offering_tbl.insert().values(
                insurance_company_id=int(company_id),
                schema_version=1,
                jurisdiction="ON",
                product="private_passenger_auto",
                market_segment=preset["market_segment"],
                policy_terms_months=preset["policy_terms_months"],
                ab_scope=preset["ab_scope"],
                ab_death_funeral_coupled=preset["ab_death_funeral_coupled"],
                offerings=preset["offerings"],
                bundles=preset["bundles"],
                notes=preset["notes"],
                updated_by="manual_preset_migration",
            )
        )


def downgrade():
    op.drop_index(
        "ix_auto_carrier_offering_insurance_company_id",
        table_name="auto_carrier_offering",
    )
    op.drop_table("auto_carrier_offering")
