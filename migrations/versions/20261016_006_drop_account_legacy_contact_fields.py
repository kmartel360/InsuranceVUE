"""Drop legacy scalar phone/email/address columns from `account`.

Part of the Finding #5 (ACCOUNTS_MODULE_AUDIT.md) full consolidation: `Account`
had three overlapping contact-info representations (legacy scalar `phone`/
`email`/`address` vs. preferred `phones`/`emails` JSON arrays and the expanded
`address1`/`address2`/`city`/`province`/`postal_code` columns). All backend
readers/writers have been migrated to the JSON arrays (phone/email) and
`address1` (address). This migration backfills any rows where the legacy
scalar had data not yet mirrored into its replacement, then drops the three
legacy columns.

As of this migration, of 253 `account` rows: 6 had `phone` set (4 missing
from `phones[]`), 6 had `email` set (4 missing from `emails[]`), and 88 had
`address` set (0 missing from `address1` — already fully synced via
`_sync_client_address()`).

Revision ID: 20261016_006
Revises: 20261016_005
Create Date: 2026-10-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20261016_006'
down_revision = '20261016_005'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # Backfill phones[] / emails[] from the legacy scalar columns where the
    # JSON array is still empty, so no contact data is silently lost.
    conn.execute(sa.text("""
        UPDATE account
        SET phones = json_build_array(json_build_object('type', 'primary', 'number', phone))
        WHERE phone IS NOT NULL AND trim(phone) != ''
          AND (phones IS NULL OR phones::text = '[]')
    """))
    conn.execute(sa.text("""
        UPDATE account
        SET emails = json_build_array(json_build_object('type', 'primary', 'email', email))
        WHERE email IS NOT NULL AND trim(email) != ''
          AND (emails IS NULL OR emails::text = '[]')
    """))
    # address1 was already fully in sync with address for every row at the
    # time this migration was written, but backfill defensively in case new
    # rows slipped in between the audit and this migration running.
    conn.execute(sa.text("""
        UPDATE account
        SET address1 = address
        WHERE address IS NOT NULL AND trim(address) != ''
          AND (address1 IS NULL OR trim(address1) = '')
    """))

    with op.batch_alter_table('account', schema=None) as batch_op:
        batch_op.drop_column('phone')
        batch_op.drop_column('email')
        batch_op.drop_column('address')


def downgrade():
    with op.batch_alter_table('account', schema=None) as batch_op:
        batch_op.add_column(sa.Column('phone', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('email', sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column('address', sa.String(length=512), nullable=True))
