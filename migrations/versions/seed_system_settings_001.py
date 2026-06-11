"""Seed initial system settings rows.

Revision ID: seed_system_settings_001
Revises: 7c4b1e92fa3d
Create Date: 2026-06-11

This migration is idempotent — it uses INSERT ... ON CONFLICT DO NOTHING
so it can be run safely on a database that already has some or all of
these rows.
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

# revision identifiers
revision = 'seed_system_settings_001'
down_revision = '7c4b1e92fa3d'
branch_labels = None
depends_on = None


# ---------------------------------------------------------------------------
# Settings catalogue
# Each row: (key, value, value_type, category, description, is_editable)
# ---------------------------------------------------------------------------
SETTINGS = [
    # ── documents ──────────────────────────────────────────────────────────
    (
        'documents.client_storage_path',
        'docs/clientdocuments',
        'string',
        'documents',
        'Root path for all client document uploads (relative to project root).',
        True,
    ),
    (
        'documents.template_storage_path',
        'instance/document_templates',
        'string',
        'documents',
        'Root path where .docx template files are stored.',
        True,
    ),
    (
        'documents.max_upload_size_mb',
        '10',
        'int',
        'documents',
        'Maximum allowed file size (MB) for document and template uploads.',
        True,
    ),
    (
        'documents.generated_output_path',
        'docs/templates',
        'string',
        'documents',
        'Base output path for template-generated documents with no associated client.',
        True,
    ),

    # ── pagination ─────────────────────────────────────────────────────────
    (
        'pagination.default_page_size',
        '50',
        'int',
        'pagination',
        'Default number of rows returned per page on all list endpoints.',
        True,
    ),
    (
        'pagination.max_page_size',
        '100',
        'int',
        'pagination',
        'Hard ceiling on the per_page / limit query parameter across all list endpoints.',
        True,
    ),

    # ── auth ───────────────────────────────────────────────────────────────
    (
        'auth.access_token_expiry_hours',
        '1',
        'int',
        'auth',
        'JWT access token lifetime in hours.',
        True,
    ),
    (
        'auth.password_reset_expiry_hours',
        '1',
        'int',
        'auth',
        'Password reset token lifetime in hours.',
        True,
    ),

    # ── renewals ───────────────────────────────────────────────────────────
    (
        'renewals.reminder_days_before',
        '30',
        'int',
        'renewals',
        'Days before policy expiry to flag a policy as due for renewal in the client list.',
        True,
    ),
    (
        'renewals.overdue_grace_days',
        '14',
        'int',
        'renewals',
        'Days past expiry before a policy is considered lapsed rather than just overdue.',
        True,
    ),

    # ── commissions ────────────────────────────────────────────────────────
    (
        'commissions.max_rate_percent',
        '100',
        'int',
        'commissions',
        'Maximum allowed commission rate (%) enforced on any company agreement.',
        True,
    ),

    # ── branding ───────────────────────────────────────────────────────────
    (
        'branding.brokerage_name',
        '',
        'string',
        'branding',
        'Brokerage name used in document headers and email footers.',
        True,
    ),
    (
        'branding.brokerage_phone',
        '',
        'string',
        'branding',
        'Contact phone printed on generated documents.',
        True,
    ),
    (
        'branding.brokerage_email',
        '',
        'string',
        'branding',
        'Reply-to / contact email for generated documents.',
        True,
    ),
    (
        'branding.brokerage_address',
        '',
        'string',
        'branding',
        'Full mailing address printed on certificates of insurance and letters.',
        True,
    ),
]


def upgrade():
    now = datetime.utcnow()

    system_settings = sa.table(
        'system_settings',
        sa.column('key', sa.String),
        sa.column('value', sa.Text),
        sa.column('value_type', sa.String),
        sa.column('category', sa.String),
        sa.column('description', sa.String),
        sa.column('is_editable', sa.Boolean),
        sa.column('created_at', sa.DateTime),
        sa.column('updated_at', sa.DateTime),
    )

    conn = op.get_bind()

    for key, value, value_type, category, description, is_editable in SETTINGS:
        # Idempotent: skip if the key already exists
        existing = conn.execute(
            sa.select(sa.text('1'))
            .select_from(system_settings)
            .where(system_settings.c.key == key)
        ).fetchone()

        if existing is None:
            conn.execute(
                system_settings.insert().values(
                    key=key,
                    value=value,
                    value_type=value_type,
                    category=category,
                    description=description,
                    is_editable=is_editable,
                    created_at=now,
                    updated_at=now,
                )
            )


def downgrade():
    """Remove only the rows inserted by this migration (leaves any user-added rows)."""
    system_settings = sa.table('system_settings', sa.column('key', sa.String))
    keys = [row[0] for row in SETTINGS]
    op.execute(
        system_settings.delete().where(
            system_settings.c.key.in_(keys)
        )
    )
