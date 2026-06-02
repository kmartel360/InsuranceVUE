"""Add entity member type: company_name column, first_name nullable, seed entity members for commercial clients

Revision ID: account_members_003
Revises: account_members_002
Create Date: 2026-06-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'account_members_003'
down_revision = 'account_members_002'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Add company_name column
    op.add_column(
        'account_members',
        sa.Column('company_name', sa.String(128), nullable=True),
    )

    # 2. Make first_name nullable (entity members have no person name)
    op.alter_column('account_members', 'first_name', nullable=True)

    # 3. Create entity members for existing commercial clients that don't already have one.
    #    Pulls company_name, phones, emails, addresses, notes from the client row.
    op.execute("""
        INSERT INTO account_members (
            customer_code, member_type, company_name, first_name,
            phones, emails, addresses, notes,
            is_primary, created_at, updated_at
        )
        SELECT
            c.customer_code,
            'entity',
            c.company_name,
            NULL,
            COALESCE(c.phones::text, '[]')::json,
            COALESCE(c.emails::text, '[]')::json,
            CASE
                WHEN c.address1 IS NOT NULL OR c.address IS NOT NULL THEN
                    json_build_array(json_build_object(
                        'type',        'mailing',
                        'is_primary',  true,
                        'address1',    COALESCE(c.address1, c.address, ''),
                        'address2',    c.address2,
                        'city',        COALESCE(c.city, ''),
                        'province',    COALESCE(c.province, ''),
                        'postal_code', COALESCE(c.postal_code, '')
                    ))
                ELSE '[]'::json
            END,
            c.notes,
            true,
            NOW(),
            NOW()
        FROM client c
        WHERE c.customer_type = 'commercial'
          AND c.company_name IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM account_members am
              WHERE am.customer_code = c.customer_code
                AND am.member_type = 'entity'
          )
    """)


def downgrade():
    # Remove seeded entity members (only those with no first_name, i.e. created by this migration)
    op.execute("""
        DELETE FROM account_members
        WHERE member_type = 'entity' AND first_name IS NULL
    """)
    op.alter_column('account_members', 'first_name', nullable=False)
    op.drop_column('account_members', 'company_name')
