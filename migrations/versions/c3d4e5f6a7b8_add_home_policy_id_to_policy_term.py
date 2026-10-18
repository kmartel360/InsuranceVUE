"""Add home_policy_id link column to policy_term

Mirrors `PolicyTerm.auto_policy_id` — links a bound PolicyTerm back to the
HomePolicy quote shell it was issued from, so the frontend/schema can expose
`home_policy_id` the same way `auto_policy_id` already works (see
app/api/policy.py:_ensure_home_policy_stub and ClientPoliciesTab.vue's isHome
navigation branch).

Revision ID: c3d4e5f6a7b8
Revises: b7c8d9e0f1a2
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c3d4e5f6a7b8'
down_revision = 'b7c8d9e0f1a2'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('policy_term', sa.Column('home_policy_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_policy_term_home_policy_id'), 'policy_term', ['home_policy_id'], unique=False)
    op.create_foreign_key(
        'fk_policy_term_home_policy_id_home_policy',
        'policy_term', 'home_policy',
        ['home_policy_id'], ['id'],
        ondelete='SET NULL',
    )

    # Backfill from the HomePolicy side (reverse of its own linked_policy_id).
    op.execute("""
        UPDATE policy_term
        SET home_policy_id = home_policy.id
        FROM home_policy
        WHERE home_policy.linked_policy_id = policy_term.id
    """)

    # The "Home" line of business had no coverage_type set — give it 'home' so the
    # existing auto/commercial coverage_type convention (see LineOfBusiness model
    # comment) is complete, and so frontend/backend "is this a home policy" checks
    # can key off coverage_type the same way they already do for 'auto'.
    op.execute("UPDATE policy_type SET coverage_type = 'home' WHERE name = 'Home' AND coverage_type IS NULL")


def downgrade():
    op.drop_constraint('fk_policy_term_home_policy_id_home_policy', 'policy_term', type_='foreignkey')
    op.drop_index(op.f('ix_policy_term_home_policy_id'), table_name='policy_term')
    op.drop_column('policy_term', 'home_policy_id')
