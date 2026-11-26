"""Retire unused/legacy system_settings rows and move liability_slip_category_name to documents."""

from datetime import datetime

import sqlalchemy as sa
from alembic import op

revision = "cleanup_system_settings_001"
down_revision = "personal_info_phones_001"
branch_labels = None
depends_on = None

RETIRED_KEYS = [
    # Legacy undotted keys from add_system_settings.py
    "storage_base_path",
    "client_documents_folder",
    "max_file_size_mb",
    "template_base_path",
    "commercial_certificate_category_name",
    "auto_binder_category_name",
    "home_binder_category_name",
    "commercial_certificate_template",
    "auto_binder_template",
    "home_binder_template",
    "liability_slip_template",
    "enable_pdf_conversion",
    "certificate_token_ttl_hours",
    "auto_categorize_certificates",
    "admin_role_name",
    "default_timezone",
    "date_format",
    "datetime_format",
    "company_name",
    "support_email",
    "default_language",
    "session_timeout_minutes",
    "default_page_size",
    "max_page_size",
    "default_sort_order",
    "enable_infinite_scroll",
    "default_category_type",
    "require_policy_for_client_docs",
    # Retired dotted keys
    "pagination.default_page_size",
    "pagination.max_page_size",
    "auth.access_token_expiry_hours",
    "auth.password_reset_expiry_hours",
    "renewals.reminder_days_before",
    "renewals.overdue_grace_days",
    "commissions.max_rate_percent",
    "branding.brokerage_name",
    "branding.brokerage_phone",
    "branding.brokerage_email",
    "branding.brokerage_address",
    "policy_rewrite.enabled",
    "migrations.client_dirs_renamed_v1",
]

CANONICAL_SETTINGS = [
    (
        "system.timezone",
        "America/Toronto",
        "string",
        "system",
        "IANA timezone used to display dates/times and timestamp generated documents across the app.",
        True,
    ),
    (
        "testing.account_reset_enabled",
        "false",
        "bool",
        "system",
        "DANGER: allow administrators to permanently reset explicitly marked fake test Accounts from an Account's overflow menu. Keep disabled outside testing.",
        True,
    ),
    (
        "documents.max_upload_size_mb",
        "10",
        "int",
        "documents",
        "Maximum allowed file size (MB) for document and template uploads (1-100 MB).",
        True,
    ),
    (
        "liability_slip_category_name",
        "LIABILITY SLIP",
        "string",
        "documents",
        "Document category automatically assigned to generated Auto liability slips.",
        True,
    ),
    (
        "documents.client_storage_path",
        "docs/clientdocuments",
        "string",
        "documents",
        "Root path for client document uploads (relative to project root or container volume).",
        True,
    ),
    (
        "documents.template_storage_path",
        "instance/document_templates",
        "string",
        "documents",
        "Root path where uploaded .docx document templates are stored.",
        True,
    ),
    (
        "documents.generated_output_path",
        "docs/templates",
        "string",
        "documents",
        "Fallback output path for generated documents with no associated client.",
        True,
    ),
]


def upgrade():
    conn = op.get_bind()
    now = datetime.utcnow()
    system_settings = sa.table(
        "system_settings",
        sa.column("key", sa.String),
        sa.column("value", sa.Text),
        sa.column("value_type", sa.String),
        sa.column("category", sa.String),
        sa.column("description", sa.String),
        sa.column("is_editable", sa.Boolean),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )

    conn.execute(system_settings.delete().where(system_settings.c.key.in_(RETIRED_KEYS)))

    # Consolidate liability_slip_category_name under the 'documents' category.
    conn.execute(
        system_settings.update()
        .where(system_settings.c.key == "liability_slip_category_name")
        .values(
            category="documents",
            description="Document category automatically assigned to generated Auto liability slips.",
            updated_at=now,
        )
    )

    for key, value, value_type, category, description, is_editable in CANONICAL_SETTINGS:
        existing = conn.execute(
            sa.select(sa.text("1"))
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
    conn = op.get_bind()
    system_settings = sa.table(
        "system_settings",
        sa.column("key", sa.String),
        sa.column("category", sa.String),
    )
    conn.execute(
        system_settings.update()
        .where(system_settings.c.key == "liability_slip_category_name")
        .values(category="certificates")
    )
