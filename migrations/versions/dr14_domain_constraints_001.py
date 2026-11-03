"""Add durable DR-14 data-domain constraints.

Revision ID: dr14_domain_constraints_001
Revises: member_version_001
"""

from alembic import op
import sqlalchemy as sa


revision = "dr14_domain_constraints_001"
down_revision = "member_version_001"
branch_labels = None
depends_on = None


_CHECKS = (
    ("account", "ck_account_phones_array", "phones IS NULL OR json_typeof(phones) = 'array'"),
    ("account", "ck_account_emails_array", "emails IS NULL OR json_typeof(emails) = 'array'"),
    ("account_members", "ck_account_members_phones_array", "phones IS NULL OR json_typeof(phones) = 'array'"),
    ("account_members", "ck_account_members_emails_array", "emails IS NULL OR json_typeof(emails) = 'array'"),
    ("account_members", "ck_account_members_addresses_array", "addresses IS NULL OR json_typeof(addresses) = 'array'"),
    ("insurance_company", "ck_insurance_company_phones_array", "phones IS NULL OR json_typeof(phones) = 'array'"),
    ("insurance_company", "ck_insurance_company_emails_array", "emails IS NULL OR json_typeof(emails) = 'array'"),
    ("policy_term", "ck_policy_term_expiry_after_start", "expiry_date IS NULL OR expiry_date > start_date"),
    ("policy_term", "ck_policy_term_commission_rate_range", "commission_rate IS NULL OR commission_rate BETWEEN 0 AND 1"),
    ("commission_structures", "ck_commission_structure_percentages_range", "brokerage_percentage BETWEEN 0 AND 100 AND branch_percentage BETWEEN 0 AND 100 AND user_percentage BETWEEN 0 AND 100"),
    ("commission_structures", "ck_commission_structure_dates", "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date"),
    ("commission_company_agreements", "ck_commission_company_agreements_rate_range", "commission_rate BETWEEN 0 AND 1"),
    ("commission_company_agreements", "ck_commission_company_agreements_dates", "end_date IS NULL OR end_date >= effective_date"),
    ("brokerage_branch_agreements", "ck_brokerage_branch_agreements_transaction_type", "transaction_type IN ('NBS', 'RWL')"),
    ("brokerage_branch_agreements", "ck_brokerage_branch_agreements_percentage_range", "brokerage_percentage BETWEEN 0 AND 100"),
    ("brokerage_branch_agreements", "ck_brokerage_branch_agreements_dates", "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date"),
    ("user_commission_agreements", "ck_user_commission_agreements_transaction_type", "transaction_type IN ('NBS', 'RWL')"),
    ("user_commission_agreements", "ck_user_commission_agreements_percentage_range", "user_percentage BETWEEN 0 AND 100"),
    ("user_commission_agreements", "ck_user_commission_agreements_dates", "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date"),
    ("policy_transactions", "ck_policy_transactions_type_supported", "transaction_type IN ('NBS', 'RWL', 'PCH', 'XLC', 'REI', 'RII', 'REW', 'NRW', 'LAP', 'PAD')"),
    ("policy_transactions", "ck_policy_transactions_status_supported", "status IN ('pending', 'confirmed', 'paid')"),
    ("policy_transactions", "ck_policy_transactions_expiry_after_start", "start_date IS NULL OR expiry_date IS NULL OR expiry_date > start_date"),
    ("policy_transactions", "ck_policy_transactions_commission_rate_range", "commission_rate IS NULL OR commission_rate BETWEEN 0 AND 1"),
    ("policy_transactions", "ck_policy_transactions_statement_month", "statement_month IS NULL OR statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'"),
    ("billing_ledger", "ck_billing_ledger_statement_month", "statement_month IS NULL OR statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'"),
    ("insurer_statements", "ck_insurer_statements_statement_month", "statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'"),
)


def upgrade():
    connection = op.get_bind()
    for table, constraint_name, expression in _CHECKS:
        invalid_count = connection.execute(sa.text(
            f"SELECT count(*) FROM {table} WHERE NOT ({expression})"
        )).scalar_one()
        if invalid_count:
            raise RuntimeError(
                f"DR-14 migration blocked: {table} has {invalid_count} row(s) "
                f"that violate {constraint_name}; assess and reconcile data first."
            )

    for table, constraint_name, expression in _CHECKS:
        op.create_check_constraint(constraint_name, table, expression)


def downgrade():
    for table, constraint_name, _ in reversed(_CHECKS):
        op.drop_constraint(constraint_name, table, type_="check")
