"""Drop the retired internal marketing module.

Revision ID: drop_marketing_module_001
Revises: schema_index_names_001
"""

from alembic import op
import sqlalchemy as sa


revision = "drop_marketing_module_001"
down_revision = "schema_index_names_001"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_table("marketing_automation_log")
    op.drop_table("marketing_email_send")
    op.drop_table("marketing_campaign")
    op.drop_table("marketing_automation")
    op.drop_table("marketing_segment")


def downgrade():
    op.create_table(
        "marketing_segment",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("filters", sa.JSON(), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "marketing_automation",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("trigger_type", sa.String(length=32), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("email_template_id", sa.Integer(), nullable=True),
        sa.Column("segment_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["email_template_id"], ["email_template.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["segment_id"], ["marketing_segment.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "marketing_campaign",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("segment_id", sa.Integer(), nullable=True),
        sa.Column("email_template_id", sa.Integer(), nullable=True),
        sa.Column("subject_override", sa.String(length=256), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("total_recipients", sa.Integer(), nullable=True),
        sa.Column("total_sent", sa.Integer(), nullable=True),
        sa.Column("total_failed", sa.Integer(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["email_template_id"], ["email_template.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["segment_id"], ["marketing_segment.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "marketing_email_send",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=True),
        sa.Column("automation_id", sa.Integer(), nullable=True),
        sa.Column("client_customer_code", sa.String(length=6), nullable=True),
        sa.Column("email_address", sa.String(length=256), nullable=False),
        sa.Column("subject", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("sent_by", sa.String(length=256), nullable=True),
        sa.ForeignKeyConstraint(["automation_id"], ["marketing_automation.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["campaign_id"], ["marketing_campaign.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["client_customer_code"], ["account.customer_code"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("marketing_email_send") as batch_op:
        batch_op.create_index("ix_marketing_email_send_automation_id", ["automation_id"])
        batch_op.create_index("ix_marketing_email_send_campaign_id", ["campaign_id"])
        batch_op.create_index("ix_marketing_email_send_client_customer_code", ["client_customer_code"])

    op.create_table(
        "marketing_automation_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("automation_id", sa.Integer(), nullable=False),
        sa.Column("client_customer_code", sa.String(length=6), nullable=True),
        sa.Column("policy_id", sa.Integer(), nullable=True),
        sa.Column("trigger_date", sa.Date(), nullable=False),
        sa.Column("email_send_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["automation_id"], ["marketing_automation.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["client_customer_code"], ["account.customer_code"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["email_send_id"], ["marketing_email_send.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["policy_id"], ["policy_term.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("marketing_automation_log") as batch_op:
        batch_op.create_index("ix_marketing_automation_log_automation_id", ["automation_id"])
        batch_op.create_index("ix_marketing_automation_log_client_customer_code", ["client_customer_code"])