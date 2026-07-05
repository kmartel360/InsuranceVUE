"""Seed two prospect X-date renewal email templates

Revision ID: seed_prospect_email_templates_001
Revises: add_prospect_quotes_001
Create Date: 2026-07-05
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import table, column
from datetime import datetime

revision = 'seed_prospect_email_templates_001'
down_revision = 'add_prospect_quotes_001'
branch_labels = None
depends_on = None

_email_template = table(
    'email_template',
    column('key',        sa.String),
    column('name',       sa.String),
    column('subject',    sa.String),
    column('body',       sa.Text),
    column('is_system',  sa.Boolean),
    column('created_at', sa.DateTime),
    column('updated_at', sa.DateTime),
)

TEMPLATES = [
    {
        'key': 'prospect_xdate_30',
        'name': 'X-Date Renewal Reminder — 30 Days',
        'subject': 'Your {lob} insurance renewal is coming up — {x_date}',
        'body': (
            'Hi {first_name},\n\n'
            'I wanted to reach out because your {lob} policy with {current_insurer} '
            'is coming up for renewal on {x_date} — just {days_remaining} days away.\n\n'
            'We have a competitive quote ready for you'
            '{quoted_premium_line}'
            ' and would love the opportunity to earn your business.\n\n'
            'Please reply to this email or give us a call at your convenience '
            'and I would be happy to walk you through the details.\n\n'
            'Kind regards,\n'
            '{broker_name}'
        ),
        'is_system': True,
    },
    {
        'key': 'prospect_xdate_45',
        'name': 'X-Date Renewal Reminder — 45 Days',
        'subject': 'Early renewal savings on your {lob} policy — expires {x_date}',
        'body': (
            'Hi {first_name},\n\n'
            'Your {lob} insurance policy with {current_insurer} renews on {x_date}. '
            'With {days_remaining} days to go, now is the perfect time to review your '
            'coverage and make sure you are getting the best value.\n\n'
            'We have already done the shopping for you'
            '{quoted_premium_line}'
            '.\n\n'
            'If you have a few minutes this week, I would love to connect and go over '
            'your options. Even if you decide to stay where you are, it is always worth '
            'knowing what else is available.\n\n'
            'Kind regards,\n'
            '{broker_name}'
        ),
        'is_system': True,
    },
]


def upgrade():
    bind = op.get_bind()
    now = datetime.utcnow()
    for tpl in TEMPLATES:
        existing = bind.execute(
            sa.text('SELECT id FROM email_template WHERE key = :key'),
            {'key': tpl['key']},
        ).fetchone()
        if not existing:
            bind.execute(
                _email_template.insert().values(
                    key=tpl['key'],
                    name=tpl['name'],
                    subject=tpl['subject'],
                    body=tpl['body'],
                    is_system=tpl['is_system'],
                    created_at=now,
                    updated_at=now,
                )
            )


def downgrade():
    bind = op.get_bind()
    for tpl in TEMPLATES:
        bind.execute(
            sa.text('DELETE FROM email_template WHERE key = :key AND is_system = true'),
            {'key': tpl['key']},
        )
