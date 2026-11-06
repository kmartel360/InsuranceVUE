"""Store suspension history and stable per-vehicle driver assignments."""

from alembic import op
import sqlalchemy as sa

revision = "auto_driver_assignments_001"
down_revision = "rewrite_quote_ui_001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("auto_driver", sa.Column("suspensions", sa.JSON(), nullable=True))
    op.add_column("auto_driver", sa.Column("vehicle_assignments", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("auto_driver", "vehicle_assignments")
    op.drop_column("auto_driver", "suspensions")
