"""Add MemberAutoProfile and PolicyDriver tables; drop auto_coverage.drivers column.

Revision ID: add_member_auto_profile_001
Revises: seed_system_settings_001
Create Date: 2026-06-11

Design rationale
----------------
Driver underwriting data (license, G-dates, claims, convictions) belongs to
the *person*, not to the policy.  Storing it in AutoCoverage.drivers JSON meant
the same person's record had to be re-entered on every new policy and could
never be queried across policies.

New tables:
  member_auto_profiles  — one-to-one with account_members; owns the driving record
  policy_drivers        — links a member to a specific policy with a role
                          (principal | occasional | excluded)

AutoCoverage.drivers JSON column is dropped; vehicles JSON remains (coverage
limits and endorsements are genuinely policy-specific).
"""
from alembic import op
import sqlalchemy as sa

revision = 'add_member_auto_profile_001'
down_revision = ('seed_system_settings_001', 'f68450558907')
branch_labels = None
depends_on = None


def upgrade():
    # ── member_auto_profiles ─────────────────────────────────────────────────
    op.create_table(
        'member_auto_profiles',
        sa.Column('id',        sa.Integer(), primary_key=True),
        sa.Column('member_id', sa.Integer(),
                  sa.ForeignKey('account_members.id', ondelete='CASCADE'),
                  nullable=False, unique=True),

        # Licence
        sa.Column('license_number',        sa.String(20),  nullable=True),
        sa.Column('license_province',      sa.String(5),   nullable=True, server_default='ON'),
        sa.Column('license_class',         sa.String(10),  nullable=True),
        sa.Column('g1_date',               sa.Date(),      nullable=True),
        sa.Column('g2_date',               sa.Date(),      nullable=True),
        sa.Column('g_date',                sa.Date(),      nullable=True),
        sa.Column('drivers_training',      sa.Boolean(),   nullable=False, server_default='false'),
        sa.Column('drivers_training_date', sa.Date(),      nullable=True),

        # Auto-underwriting personal details
        sa.Column('gender',         sa.String(16),  nullable=True),
        sa.Column('marital_status', sa.String(20),  nullable=True),
        sa.Column('occupation',     sa.String(128), nullable=True),
        sa.Column('retired',        sa.Boolean(),   nullable=False, server_default='false'),

        # Insurance history
        sa.Column('continuously_insured_since', sa.Date(),      nullable=True),
        sa.Column('current_carrier',            sa.String(128), nullable=True),
        sa.Column('current_company_since',      sa.Date(),      nullable=True),

        # Loss / conviction history (JSON arrays)
        sa.Column('claims',      sa.JSON(), nullable=True),
        sa.Column('convictions', sa.JSON(), nullable=True),

        sa.Column('created_at', sa.DateTime(), nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column('updated_at', sa.DateTime(), nullable=False,
                  server_default=sa.text("NOW()")),
    )
    op.create_index('ix_member_auto_profiles_member_id',
                    'member_auto_profiles', ['member_id'], unique=True)

    # ── policy_drivers ───────────────────────────────────────────────────────
    op.create_table(
        'policy_drivers',
        sa.Column('id',        sa.Integer(), primary_key=True),
        sa.Column('policy_id', sa.Integer(),
                  sa.ForeignKey('policy.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('member_id', sa.Integer(),
                  sa.ForeignKey('account_members.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('role', sa.String(20), nullable=False, server_default='principal'),
        sa.Column('principal_vehicle_id', sa.String(32), nullable=True),

        sa.UniqueConstraint('policy_id', 'member_id', name='uq_policy_driver'),
    )
    op.create_index('ix_policy_drivers_policy_id',  'policy_drivers', ['policy_id'])
    op.create_index('ix_policy_drivers_member_id',  'policy_drivers', ['member_id'])

    # ── drop auto_coverage.drivers ───────────────────────────────────────────
    op.drop_column('auto_coverage', 'drivers')


def downgrade():
    # Restore drivers column (empty — data not recoverable)
    op.add_column('auto_coverage',
                  sa.Column('drivers', sa.JSON(), nullable=True))

    op.drop_index('ix_policy_drivers_member_id', table_name='policy_drivers')
    op.drop_index('ix_policy_drivers_policy_id',  table_name='policy_drivers')
    op.drop_table('policy_drivers')

    op.drop_index('ix_member_auto_profiles_member_id', table_name='member_auto_profiles')
    op.drop_table('member_auto_profiles')
