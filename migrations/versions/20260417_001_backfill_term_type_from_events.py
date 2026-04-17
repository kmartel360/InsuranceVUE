"""Backfill term_type from inception event transaction_type

Revision ID: 20260417_001
Revises: 9125773728e8
Create Date: 2026-04-17

The term_type column was added in 20260224_003 but was backfilled blindly
from the boolean is_renewal flag.  That flag was itself sometimes wrong for
manually-created or imported policies.

This migration re-backfills using a two-pass strategy:

  Pass 1 — authoritative: read the earliest NBS or RWL inception event for
  each policy and use its transaction_type.  This is the value the system
  actually recorded at booking time and is the most reliable signal.

  Pass 2 — safety net: for the small set of policies that have NO NBS/RWL
  events at all (drafts, quotes, manually-entered data), fall back to
  is_renewal (True → 'RWL', False/NULL → 'NBS').

The downgrade restores the previous blind-backfill behaviour (is_renewal
only) so it is safe to roll back.
"""
from alembic import op
import sqlalchemy as sa

revision = '20260417_001'
down_revision = '9125773728e8'
branch_labels = None
depends_on = None


def upgrade():
    # ------------------------------------------------------------------
    # Pass 1: use the earliest NBS or RWL event per policy as the source
    # of truth.  DISTINCT ON guarantees exactly one row per policy_id,
    # ordered by effective_date ASC then id ASC so we always pick the
    # true inception event.
    # ------------------------------------------------------------------
    op.execute("""
        UPDATE policy p
        SET term_type = pe.transaction_type
        FROM (
            SELECT DISTINCT ON (policy_id)
                   policy_id,
                   transaction_type
            FROM   policy_event
            WHERE  transaction_type IN ('NBS', 'RWL')
              AND  deleted_at IS NULL
            ORDER  BY policy_id, effective_date ASC NULLS LAST, id ASC
        ) pe
        WHERE p.id = pe.policy_id
    """)

    # ------------------------------------------------------------------
    # Pass 2: policies with no NBS/RWL events at all (pure drafts, quotes
    # that were never issued, or legacy records without events).
    # Fall back to the is_renewal boolean.
    # ------------------------------------------------------------------
    op.execute("""
        UPDATE policy
        SET term_type = CASE
                            WHEN is_renewal = TRUE  THEN 'RWL'
                            ELSE 'NBS'
                        END
        WHERE term_type IS NULL
    """)


def downgrade():
    # Restore the original (less reliable) blind backfill from is_renewal.
    op.execute("""
        UPDATE policy
        SET term_type = CASE WHEN is_renewal = TRUE THEN 'RWL' ELSE 'NBS' END
    """)
