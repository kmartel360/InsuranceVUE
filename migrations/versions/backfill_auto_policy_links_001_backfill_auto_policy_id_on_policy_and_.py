"""backfill auto_policy_id on policy and create stub AutoPolicy records

Revision ID: backfill_auto_policy_links_001
Revises: 58d657789088
Create Date: 2026-08-30 23:38:49.489760

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text
import uuid as _uuid
from datetime import datetime


# revision identifiers, used by Alembic.
revision = 'backfill_auto_policy_links_001'
down_revision = '58d657789088'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()

    # Find all auto-LOB policies missing an auto_policy_id
    orphans = conn.execute(text("""
        SELECT p.id, p.policy_number, p.insurance_company_id,
               p.start_date, p.expiry_date, p.premium, p.policy_status,
               p.client_customer_code,
               COALESCE(a.name, p.client_customer_code) AS insured_name
        FROM policy p
        JOIN policy_type pt ON p.line_of_business_id = pt.id
        LEFT JOIN account a ON a.customer_code = p.client_customer_code
        WHERE pt.coverage_type = 'auto'
          AND p.auto_policy_id IS NULL
    """)).fetchall()

    now = datetime.utcnow()

    for row in orphans:
        # Skip if a reverse-linked AutoPolicy already exists
        existing = conn.execute(text(
            "SELECT id FROM auto_policy WHERE linked_policy_id = :pid"
        ), {"pid": row.id}).fetchone()

        if existing:
            conn.execute(text(
                "UPDATE policy SET auto_policy_id = :apid WHERE id = :pid"
            ), {"apid": existing.id, "pid": row.id})
            continue

        status = row.policy_status if row.policy_status in ("active", "cancelled", "expired") else "active"
        result = conn.execute(text("""
            INSERT INTO auto_policy
                (policy_number, insured_name, insurance_company_id,
                 start_date, expiry_date, premium,
                 client_customer_code, linked_policy_id,
                 policy_status, created_at, updated_at)
            VALUES
                (:policy_number, :insured_name, :insurance_company_id,
                 :start_date, :expiry_date, :premium,
                 :client_customer_code, :linked_policy_id,
                 :policy_status, :now, :now)
            RETURNING id
        """), {
            "policy_number": row.policy_number,
            "insured_name": row.insured_name,
            "insurance_company_id": row.insurance_company_id,
            "start_date": row.start_date,
            "expiry_date": row.expiry_date,
            "premium": row.premium,
            "client_customer_code": row.client_customer_code,
            "linked_policy_id": row.id,
            "policy_status": status,
            "now": now,
        })
        new_id = result.fetchone()[0]
        conn.execute(text(
            "UPDATE policy SET auto_policy_id = :apid WHERE id = :pid"
        ), {"apid": new_id, "pid": row.id})


def downgrade():
    pass  # data-only migration; not reversible
