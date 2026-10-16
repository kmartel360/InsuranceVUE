"""Seed system.timezone setting.

Revision ID: seed_system_timezone_001
Revises: 484a5d03c9cd
Create Date: 2026-10-16

Adds the app-wide display timezone setting under the (new) 'system' category,
following the dotted category.key convention used by seed_system_settings_001.
Idempotent — skips the insert if the key already exists.
"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

# revision identifiers
revision = 'seed_system_timezone_001'
down_revision = '484a5d03c9cd'
branch_labels = None
depends_on = None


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

    existing = conn.execute(
        sa.select(sa.text('1'))
        .select_from(system_settings)
        .where(system_settings.c.key == 'system.timezone')
    ).fetchone()

    if existing is None:
        conn.execute(
            system_settings.insert().values(
                key='system.timezone',
                value='America/Toronto',
                value_type='string',
                category='system',
                description='IANA timezone used to display dates/times and to timestamp '
                             'generated documents consistently across the app.',
                is_editable=True,
                created_at=now,
                updated_at=now,
            )
        )


def downgrade():
    system_settings = sa.table('system_settings', sa.column('key', sa.String))
    op.execute(
        system_settings.delete().where(system_settings.c.key == 'system.timezone')
    )
