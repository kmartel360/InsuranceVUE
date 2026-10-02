"""document_template field_mappings to JSON, drop custom_fields, add template_purpose

Revision ID: 33a79b5a26bd
Revises: 01019beab2a2
Create Date: 2026-10-01 16:17:03.876982

Existing document_templates rows are intentionally cleared rather than cast —
all templates will be manually re-uploaded/reconfigured after this migration
(confirmed acceptable; no production data preservation needed for this table).
document_generation_log rows are cleared too since they FK to template_id.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '33a79b5a26bd'
down_revision = '01019beab2a2'
branch_labels = None
depends_on = None


def upgrade():
    # Clear existing rows — field_mappings (TEXT-encoded JSON string) can't be
    # losslessly cast to the new native JSON column for every historical row
    # shape, and these templates are being redone anyway.
    op.execute("DELETE FROM document_generation_log")
    op.execute("DELETE FROM document_templates")

    with op.batch_alter_table('document_templates', schema=None) as batch_op:
        batch_op.add_column(sa.Column('template_purpose', sa.String(length=50), nullable=True))
        batch_op.create_index(batch_op.f('ix_document_templates_template_purpose'), ['template_purpose'], unique=False)
        batch_op.drop_column('custom_fields')
        batch_op.drop_column('field_mappings')
        batch_op.add_column(sa.Column('field_mappings', sa.JSON(), nullable=False))


def downgrade():
    with op.batch_alter_table('document_templates', schema=None) as batch_op:
        batch_op.drop_column('field_mappings')
        batch_op.add_column(sa.Column('field_mappings', sa.TEXT(), nullable=False))
        batch_op.add_column(sa.Column('custom_fields', sa.TEXT(), autoincrement=False, nullable=True))
        batch_op.drop_index(batch_op.f('ix_document_templates_template_purpose'))
        batch_op.drop_column('template_purpose')

