"""VOIDED - originally pushed event values onto policy records (wrong direction)

Revision ID: 20260225_001
Revises: 20260224_006
Create Date: 2026-02-25

THIS MIGRATION WAS INCORRECT and has been replaced by 20260225_002.
It pushed event LOB/company onto policy records, overwriting corrections
made via the Data Migration policy review tab.

The correct direction is policy → events (policy is the source of truth).
See 20260225_002_correct_event_lob_from_policy.py.

This file is kept as a no-op to preserve the Alembic revision chain.
"""
from alembic import op

revision = '20260225_001'
down_revision = '20260224_006'
branch_labels = None
depends_on = None


def upgrade():
    # No-op — original logic was incorrect (pushed event→policy, wrong direction)
    pass


def downgrade():
    pass
