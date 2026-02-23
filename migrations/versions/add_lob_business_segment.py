"""Add business_segment to LineOfBusiness (policy_type table)

Classifies each line of business as 'personal' or 'commercial' so that
analytics can report personal lines vs commercial lines accurately at the
policy level, rather than relying on the client's customer_type.

Revision ID: add_lob_business_segment
Revises: 20260319_004
Create Date: 2026-02-23
"""

from alembic import op
import sqlalchemy as sa

revision = 'add_lob_business_segment'
down_revision = '20260319_004'
branch_labels = None
depends_on = None


# Segment defaults keyed by known LOB name (lower-case for case-insensitive match)
_PERSONAL_LOBS = {'auto', 'home', 'boat', 'rental', 'life', 'travel', 'tenant'}
_COMMERCIAL_LOBS = {'commercial', 'fleet', 'garage', 'cgl', 'bop', 'commercial auto'}

# Substrings used as fallback for non-standard LOB names
_COMMERCIAL_SUBSTRINGS = ('commercial', 'fleet', 'garage', 'cgl')
_PERSONAL_SUBSTRINGS = ('auto', 'home', 'boat', 'rental', 'tenant', 'life')


def upgrade():
    # Add nullable column (NULL = unclassified, will be set by data migration below)
    op.add_column(
        'policy_type',
        sa.Column('business_segment', sa.String(20), nullable=True)
    )

    # Back-fill known LOB names using raw SQL so we don't need ORM models
    conn = op.get_bind()

    rows = conn.execute(sa.text("SELECT id, name FROM policy_type")).fetchall()
    for row in rows:
        name_lower = (row.name or '').lower().strip()
        if name_lower in _PERSONAL_LOBS:
            segment = 'personal'
        elif name_lower in _COMMERCIAL_LOBS:
            segment = 'commercial'
        elif any(s in name_lower for s in _COMMERCIAL_SUBSTRINGS):
            segment = 'commercial'
        elif any(s in name_lower for s in _PERSONAL_SUBSTRINGS):
            segment = 'personal'
        else:
            segment = None  # Unknown — admin can set via UI
        conn.execute(
            sa.text("UPDATE policy_type SET business_segment = :seg WHERE id = :id"),
            {"seg": segment, "id": row.id}
        )


def downgrade():
    op.drop_column('policy_type', 'business_segment')
