"""Add policy rewrite pilot enrollment and global kill switch."""

from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = "policy_rewrite_rollout_001"
down_revision = "social_content_workspace_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "account",
        sa.Column(
            "policy_rewrite_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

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
    now = datetime.utcnow()
    op.get_bind().execute(
        system_settings.insert().values(
            key="policy_rewrite.enabled",
            value="false",
            value_type="bool",
            category="system",
            description=(
                "Global kill switch for new policy rewrite pilot enrollment. "
                "Turning this off does not move existing rewrite policies to the legacy workflow."
            ),
            is_editable=True,
            created_at=now,
            updated_at=now,
        )
    )


def downgrade():
    op.drop_column("account", "policy_rewrite_enabled")
    op.execute(
        sa.text(
            "DELETE FROM system_settings WHERE key = 'policy_rewrite.enabled' "
            "AND category = 'system'"
        )
    )
