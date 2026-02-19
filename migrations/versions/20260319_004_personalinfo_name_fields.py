"""Add first_name, middle_name, last_name to personal_info (replace full_name)

Revision ID: 20260319_004
Revises: 20260319_003
Create Date: 2026-02-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text

revision = '20260319_004'
down_revision = '20260319_003'
branch_labels = None
depends_on = None


def upgrade():
    # Add new name columns
    op.add_column('personal_info', sa.Column('first_name', sa.String(128), nullable=True))
    op.add_column('personal_info', sa.Column('middle_name', sa.String(128), nullable=True))
    op.add_column('personal_info', sa.Column('last_name', sa.String(128), nullable=True))

    # Migrate existing full_name data into first_name / last_name
    conn = op.get_bind()
    conn.execute(text("""
        UPDATE personal_info
        SET
            first_name = CASE
                WHEN full_name IS NOT NULL AND length(trim(full_name)) > 0
                THEN split_part(trim(full_name), ' ', 1)
                ELSE NULL
            END,
            last_name = CASE
                WHEN full_name IS NOT NULL AND position(' ' in trim(full_name)) > 0
                THEN substring(trim(full_name) FROM position(' ' in trim(full_name)) + 1)
                ELSE NULL
            END
    """))

    # Drop old full_name column
    op.drop_column('personal_info', 'full_name')


def downgrade():
    op.add_column('personal_info', sa.Column('full_name', sa.String(256), nullable=True))

    conn = op.get_bind()
    conn.execute(text("""
        UPDATE personal_info
        SET full_name = TRIM(
            COALESCE(first_name, '') || ' ' ||
            COALESCE(middle_name, '') || ' ' ||
            COALESCE(last_name, '')
        )
    """))

    op.drop_column('personal_info', 'last_name')
    op.drop_column('personal_info', 'middle_name')
    op.drop_column('personal_info', 'first_name')
