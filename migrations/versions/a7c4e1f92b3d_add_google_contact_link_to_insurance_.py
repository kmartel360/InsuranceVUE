"""add google contact link to insurance_company

Revision ID: a7c4e1f92b3d
Revises: e5a64d0e4e6c
Create Date: 2026-08-05 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a7c4e1f92b3d'
down_revision = 'e5a64d0e4e6c'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'insurance_company',
        sa.Column('google_contact_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_insurance_company_google_contact',
        'insurance_company', 'google_contact',
        ['google_contact_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        'ix_insurance_company_google_contact_id',
        'insurance_company', ['google_contact_id'],
    )

    op.add_column(
        'google_contact',
        sa.Column('matched_insurance_company_id', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_google_contact_matched_insurance_company',
        'google_contact', 'insurance_company',
        ['matched_insurance_company_id'], ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        'ix_google_contact_matched_insurance_company_id',
        'google_contact', ['matched_insurance_company_id'],
    )


def downgrade():
    op.drop_index('ix_google_contact_matched_insurance_company_id', table_name='google_contact')
    op.drop_constraint('fk_google_contact_matched_insurance_company', 'google_contact', type_='foreignkey')
    op.drop_column('google_contact', 'matched_insurance_company_id')

    op.drop_index('ix_insurance_company_google_contact_id', table_name='insurance_company')
    op.drop_constraint('fk_insurance_company_google_contact', 'insurance_company', type_='foreignkey')
    op.drop_column('insurance_company', 'google_contact_id')
