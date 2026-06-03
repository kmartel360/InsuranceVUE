"""Backfill policy_insureds for entity members on commercial clients

Links the entity AccountMember (commercial identity) to all existing policies
for each commercial client as a named_insured.  Migration 003 seeded the entity
members but did not create the PolicyInsured junction rows.

Revision ID: account_members_004
Revises: account_members_003
Create Date: 2026-06-03
"""
from alembic import op

revision = 'account_members_004'
down_revision = 'account_members_003'
branch_labels = None
depends_on = None


def upgrade():
    # Link every commercial entity member to all policies belonging to its client.
    # The UniqueConstraint (policy_id, member_id) prevents duplicates via ON CONFLICT.
    op.execute("""
        INSERT INTO policy_insureds (policy_id, member_id, role)
        SELECT p.id, am.id, 'named_insured'
        FROM policy p
        JOIN account_members am
          ON am.customer_code = p.client_customer_code
         AND am.member_type = 'entity'
        ON CONFLICT (policy_id, member_id) DO NOTHING
    """)


def downgrade():
    # Remove policy_insured rows where the member is an entity type.
    # Scoped to entity members only to avoid touching manually-assigned rows.
    op.execute("""
        DELETE FROM policy_insureds pi
        USING account_members am
        WHERE pi.member_id = am.id
          AND am.member_type = 'entity'
    """)
