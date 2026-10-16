"""Add auto_driver.member_id (nullable) + backfill from linked_member_id and
global name+DOB matching against account_member, per
design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md.

Revision ID: 20261016_002
Revises: 20261016_001
Create Date: 2026-10-16
"""
from alembic import op
import sqlalchemy as sa

revision = '20261016_002'
down_revision = '20261016_001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('auto_driver', sa.Column('member_id', sa.Integer, nullable=True))
    op.create_foreign_key(
        'fk_auto_driver_member_id', 'auto_driver', 'account_members',
        ['member_id'], ['id'], ondelete='RESTRICT',
    )
    op.create_index('ix_auto_driver_member_id', 'auto_driver', ['member_id'])

    conn = op.get_bind()

    # Step 1: carry forward any already-set linked_member_id values.
    conn.execute(sa.text(
        "UPDATE auto_driver SET member_id = linked_member_id WHERE linked_member_id IS NOT NULL"
    ))

    # Step 2: for remaining unmatched rows, attempt a global (not account-scoped)
    # name match against account_members. DOB must agree where the member
    # record has one on file; a NULL dob on the member side is treated as "no
    # conflict" (probable match) rather than a blocker, since many Member
    # records were created without DOB. Only auto-apply when exactly one
    # candidate exists.
    unmatched = conn.execute(sa.text(
        "SELECT id, first_name, last_name, date_of_birth FROM auto_driver WHERE member_id IS NULL"
    )).fetchall()

    for row in unmatched:
        driver_id, first_name, last_name, dob = row
        if not first_name or not last_name:
            continue
        candidates = conn.execute(sa.text(
            "SELECT id FROM account_members "
            "WHERE lower(first_name) = lower(:fn) AND lower(last_name) = lower(:ln) "
            "AND (dob IS NULL OR dob = :dob)"
        ), {"fn": first_name, "ln": last_name, "dob": dob}).fetchall()
        if len(candidates) == 1:
            conn.execute(sa.text(
                "UPDATE auto_driver SET member_id = :mid WHERE id = :did"
            ), {"mid": candidates[0][0], "did": driver_id})


def downgrade():
    op.drop_index('ix_auto_driver_member_id', table_name='auto_driver')
    op.drop_constraint('fk_auto_driver_member_id', 'auto_driver', type_='foreignkey')
    op.drop_column('auto_driver', 'member_id')
