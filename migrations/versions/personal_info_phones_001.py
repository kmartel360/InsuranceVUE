"""Add office_phone, mobile_phone, and primary_phone_type to personal_info."""

import sqlalchemy as sa
from alembic import op

revision = "personal_info_phones_001"
down_revision = "iam_role_permissions_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("personal_info", sa.Column("office_phone", sa.String(length=64), nullable=True))
    op.add_column("personal_info", sa.Column("mobile_phone", sa.String(length=64), nullable=True))
    op.add_column("personal_info", sa.Column("primary_phone_type", sa.String(length=16), nullable=True))
    op.execute(
        sa.text(
            "UPDATE personal_info "
            "SET office_phone = phone, primary_phone_type = 'office' "
            "WHERE phone IS NOT NULL AND TRIM(phone) <> '' AND office_phone IS NULL"
        )
    )


def downgrade():
    op.drop_column("personal_info", "primary_phone_type")
    op.drop_column("personal_info", "mobile_phone")
    op.drop_column("personal_info", "office_phone")
