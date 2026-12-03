"""Policy lifecycle rewrite quotes, changes, cancellations, documents, and ledgers."""

from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import CheckConstraint

from app.db import utc_now
from app.extensions import db

from .base import ReconciliationMixin, VersionedMixin


class PolicyRewriteQuote(VersionedMixin, db.Model):
    """A policy quote in the isolated rewrite workflow."""
    __tablename__ = "policy_rewrite_quotes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('quote', 'issued', 'withdrawn')",
            name="ck_policy_rewrite_quotes_status",
        ),
        CheckConstraint(
            "expiry_date > start_date",
            name="ck_policy_rewrite_quotes_dates",
        ),
        CheckConstraint(
            "premium IS NULL OR premium >= 0",
            name="ck_policy_rewrite_quotes_premium_nonnegative",
        ),
        CheckConstraint(
            "statement_month IS NULL OR statement_month ~ "
            "'^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_policy_rewrite_quotes_statement_month",
        ),
        db.Index(
            "uq_policy_rewrite_quotes_issued_policy_number",
            "insurance_company_id",
            "policy_number",
            unique=True,
            postgresql_where=db.text("status = 'issued' AND policy_number IS NOT NULL AND renewal_of_id IS NULL"),
        ),
        db.Index("uq_rewrite_issued_renewal", "renewal_of_id", unique=True,
                 postgresql_where=db.text("status = 'issued' AND renewal_of_id IS NOT NULL")),
        db.UniqueConstraint(
            "legacy_policy_term_id",
            name="uq_policy_rewrite_quotes_legacy_policy_term",
        ),
        CheckConstraint(
            "(renewal_of_id IS NULL AND insurer_issued_at IS NULL AND renewal_source_snapshot IS NULL) OR "
            "(renewal_of_id IS NOT NULL AND renewal_source_snapshot IS NOT NULL)",
            name="ck_rewrite_renewal_context"),
        CheckConstraint(
            "renewal_status IN ('pending', 'contacted', 'quoted', 'renewed', 'lost', 'non_renewed')",
            name="ck_policy_rewrite_quotes_renewal_status",
        ),
        CheckConstraint(
            "import_source IS NULL OR import_source = 'legacy_import'",
            name="ck_policy_rewrite_quotes_import_source",
        ),
        db.Index(
            "ix_policy_rewrite_quotes_writer_status_expiry",
            "writing_user_id",
            "status",
            "expiry_date",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6),
        db.ForeignKey("account.customer_code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(16), nullable=False, default="quote", server_default="quote")
    renewal_status = db.Column(
        db.String(16), nullable=False, default="pending", server_default="pending"
    )
    renewal_of_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), index=True)
    insurer_issued_at = db.Column(db.DateTime(timezone=True))
    renewal_source_snapshot = db.Column(db.JSON, nullable=True, default=None)
    legacy_policy_term_id = db.Column(db.Integer)
    import_source = db.Column(db.String(32))
    opening_premium_unrecorded = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    assets_unrecorded = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    is_historical_stub = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    policy_number = db.Column(db.String(64))
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey("insurance_company.id"), nullable=False
    )
    line_of_business_id = db.Column(
        db.Integer, db.ForeignKey("policy_type.id"), nullable=False
    )
    commission_agreement_id = db.Column(
        db.Integer,
        db.ForeignKey("commission_company_agreements.id", ondelete="RESTRICT"),
        nullable=False,
    )
    brokerage_branch_agreement_id = db.Column(
        db.Integer,
        db.ForeignKey("brokerage_branch_agreements.id", ondelete="RESTRICT"),
        nullable=True,
    )
    user_commission_agreement_id = db.Column(
        db.Integer,
        db.ForeignKey("user_commission_agreements.id", ondelete="RESTRICT"),
        nullable=True,
    )
    brokerage_id = db.Column(
        db.Integer, db.ForeignKey("brokerages.id", ondelete="RESTRICT"), nullable=False
    )
    branch_id = db.Column(
        db.Integer, db.ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False
    )
    writing_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    start_date = db.Column(db.Date, nullable=False, index=True)
    expiry_date = db.Column(db.Date, nullable=False)
    x_date_follow_up_date = db.Column(db.Date, nullable=True)
    x_date_dismissed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    premium = db.Column(db.Numeric(12, 2))
    statement_month = db.Column(db.String(7))
    named_insureds = db.Column(db.JSON, nullable=False, default=list)
    contract_data = db.Column(db.JSON, nullable=False, default=dict)
    policy_information = db.Column(
        db.JSON, nullable=False, default=dict, server_default=db.text("'{}'")
    )
    commission_basis = db.Column(db.JSON, nullable=False)
    notes = db.Column(db.Text)
    issued_at = db.Column(db.DateTime)
    issued_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    account = db.relationship("Account", foreign_keys=[client_customer_code])


class PolicyRewriteCancellation(db.Model):
    """Whole-term cancellation with immutable coverage/impact evidence."""
    __tablename__ = "policy_rewrite_cancellations"
    __table_args__ = (
        db.Index("uq_rewrite_active_cancellation", "quote_id", unique=True,
                 postgresql_where=db.text("restored_at IS NULL")),
        CheckConstraint("restoration_type IS NULL OR restoration_type IN ('rescind', 'reinstate')",
                        name="ck_rewrite_restoration_type"),
        CheckConstraint("(restored_at IS NULL) = (restoration_type IS NULL)",
                        name="ck_rewrite_restoration_state"),
        CheckConstraint("cancellation_type IN ('ordinary', 'renewal')",
                        name="ck_rewrite_cancellation_type"),
    )
    id = db.Column(db.Integer, primary_key=True)
    quote_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False, index=True)
    effective_at = db.Column(db.DateTime(timezone=True), nullable=False)
    cancellation_type = db.Column(db.String(16), nullable=False, default="ordinary", server_default="ordinary")
    bound_at = db.Column(db.DateTime(timezone=True), nullable=False)
    contract_snapshot = db.Column(db.JSON, nullable=False)
    affected_change_ids = db.Column(db.JSON, nullable=False)
    invalidated_draft_ids = db.Column(db.JSON, nullable=False)
    reason = db.Column(db.Text)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    restored_at = db.Column(db.DateTime(timezone=True))
    restoration_type = db.Column(db.String(16))
    restored_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))


class PolicyRewriteLifecycleTransaction(ReconciliationMixin, db.Model):
    """Cancellation ledger, including linked inverses and explicit adjustments."""
    __tablename__ = "policy_rewrite_lifecycle_transactions"
    __table_args__ = (
        CheckConstraint("transaction_type IN ('XLC', 'XLC_REV', 'PCH_VOID', 'PCH_RESTORE', 'ADJ')",
                        name="ck_rewrite_lifecycle_transaction_type"),
        CheckConstraint("status IN ('pending', 'confirmed')", name="ck_rewrite_lifecycle_financial_status"),
        CheckConstraint("statement_month IS NULL OR statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'",
                        name="ck_rewrite_lifecycle_statement_month"),
        CheckConstraint(
            "(status = 'pending' AND statement_month IS NULL AND gross_commission IS NULL "
            "AND brokerage_amount IS NULL AND branch_amount IS NULL AND agent_amount IS NULL) OR "
            "(status = 'confirmed' AND premium IS NOT NULL AND statement_month IS NOT NULL "
            "AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL "
            "AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)",
            name="ck_rewrite_lifecycle_readiness"),
        CheckConstraint(
            "(transaction_type = 'XLC' AND inverse_of_id IS NULL AND original_change_transaction_id IS NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type = 'PCH_VOID' AND inverse_of_id IS NULL AND original_change_transaction_id IS NOT NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type IN ('XLC_REV', 'PCH_RESTORE') AND inverse_of_id IS NOT NULL AND original_change_transaction_id IS NULL AND adjustment_of_id IS NULL) OR "
            "(transaction_type = 'ADJ' AND adjustment_of_id IS NOT NULL AND inverse_of_id IS NULL AND original_change_transaction_id IS NULL)",
            name="ck_rewrite_lifecycle_owner"),
        CheckConstraint("renewal_transaction_id IS NULL OR transaction_type = 'XLC'",
                        name="ck_rewrite_lifecycle_renewal_link"),
        db.Index("uq_rewrite_cancellation_transaction", "cancellation_id", "transaction_type", unique=True,
                 postgresql_where=db.text("transaction_type IN ('XLC', 'XLC_REV')")),
        db.UniqueConstraint("cancellation_id", "original_change_transaction_id", name="uq_rewrite_cancellation_change_void"),
        db.UniqueConstraint(
            "legacy_transaction_id",
            name="uq_policy_rewrite_lifecycle_transactions_legacy_transaction",
        ),
        db.Index(
            "ix_policy_rewrite_lifecycle_tx_pending",
            "quote_id",
            "effective_date",
            postgresql_where=db.text("status = 'pending'"),
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    legacy_transaction_id = db.Column(db.Integer)
    quote_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False, index=True)
    cancellation_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_cancellations.id", ondelete="RESTRICT"), nullable=False, index=True)
    transaction_type = db.Column(db.String(16), nullable=False)
    effective_date = db.Column(db.Date, nullable=False)
    premium = db.Column(db.Numeric(12, 2))
    status = db.Column(db.String(16), nullable=False)
    statement_month = db.Column(db.String(7))
    gross_commission = db.Column(db.Numeric(12, 2))
    brokerage_amount = db.Column(db.Numeric(12, 2))
    branch_amount = db.Column(db.Numeric(12, 2))
    agent_amount = db.Column(db.Numeric(12, 2))
    agreement_snapshot = db.Column(db.JSON, nullable=False)
    original_change_transaction_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_transactions.id", ondelete="RESTRICT"))
    renewal_transaction_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_transactions.id", ondelete="RESTRICT"))
    inverse_of_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_lifecycle_transactions.id", ondelete="RESTRICT"), unique=True)
    adjustment_of_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_lifecycle_transactions.id", ondelete="RESTRICT"))
    reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))


class PolicyRewriteChange(db.Model):
    """Independent draft and recorded state for a sequential term change."""
    __tablename__ = "policy_rewrite_changes"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'issued', 'reversed', 'withdrawn')", name="ck_rewrite_change_status"),
        db.UniqueConstraint(
            "legacy_transaction_id",
            name="uq_policy_rewrite_changes_legacy_transaction",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    legacy_transaction_id = db.Column(db.Integer)
    quote_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"), nullable=False, index=True)
    source_change_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_changes.id", ondelete="RESTRICT"))
    status = db.Column(db.String(16), nullable=False, default="draft")
    effective_at = db.Column(db.DateTime(timezone=True), nullable=False)
    premium = db.Column(db.Numeric(12, 2))
    notes = db.Column(db.Text)
    contract_snapshot = db.Column(db.JSON, nullable=False)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))
    issued_at = db.Column(db.DateTime(timezone=True))
    bound_at = db.Column(db.DateTime(timezone=True))
    reversed_at = db.Column(db.DateTime(timezone=True))


class PolicyRewriteRevision(db.Model):
    """Immutable review or issue snapshot for a rewrite quote."""
    __tablename__ = "policy_rewrite_revisions"
    __table_args__ = (
        CheckConstraint(
            "revision_type IN ('review', 'issue', 'change_review', 'change_issue', "
            "'asset_baseline', 'asset_edit')",
            name="ck_policy_rewrite_revisions_type",
        ),
        db.Index("uq_policy_rewrite_revision_version_type", "quote_id", "quote_version", "revision_type", unique=True, postgresql_where=db.text("change_id IS NULL")),
        db.Index("uq_rewrite_change_revision", "change_id", "quote_version", "revision_type", unique=True, postgresql_where=db.text("change_id IS NOT NULL")),
    )

    id = db.Column(db.Integer, primary_key=True)
    quote_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quote_version = db.Column(db.Integer, nullable=False)
    change_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_changes.id", ondelete="RESTRICT"), index=True)
    revision_type = db.Column(db.String(16), nullable=False)
    contract_snapshot = db.Column(db.JSON, nullable=False)
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class PolicyRewriteDocumentTemplate(db.Model):
    """A rewrite-only DOCX or fillable-PDF generation template."""
    __tablename__ = "policy_rewrite_document_templates"
    __table_args__ = (
        CheckConstraint(
            "selection_type IN ('policy', 'vehicle', 'location')",
            name="ck_rewrite_document_template_selection",
        ),
        db.ForeignKeyConstraint(
            ["form_id", "form_version"],
            ["coverage_builder_rewrite_form_versions.form_id", "coverage_builder_rewrite_form_versions.number"],
            name="fk_rewrite_document_template_form_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(contract_type IS NOT NULL AND contract_type = 'form' AND form_id IS NOT NULL AND form_version IS NOT NULL) OR "
            "((contract_type IS NULL OR contract_type <> 'form') AND form_id IS NULL AND form_version IS NULL)",
            name="ck_rewrite_document_template_form_scope",
        ),
        CheckConstraint(
            "file_type IN ('docx', 'pdf_form')",
            name="ck_policy_rewrite_document_templates_file_type",
        ),
        db.Index(
            "uq_policy_rewrite_document_templates_active_replacement",
            "replaces_template_id",
            unique=True,
            postgresql_where=db.text("is_active IS TRUE AND replaces_template_id IS NOT NULL"),
            sqlite_where=db.text("is_active = 1 AND replaces_template_id IS NOT NULL"),
        ),
        db.Index(
            "ix_policy_rewrite_document_templates_form_version",
            "form_id",
            "form_version",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text)
    purpose = db.Column(db.String(50), nullable=False, index=True)
    contract_type = db.Column(db.String(32), nullable=True, index=True)
    selection_type = db.Column(db.String(16), nullable=False, default="policy", server_default="policy")
    form_id = db.Column(db.Integer, nullable=True)
    form_version = db.Column(db.Integer, nullable=True)
    line_of_business_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_type.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_category_id = db.Column(
        db.Integer,
        db.ForeignKey("document_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    field_mappings = db.Column(db.JSON, nullable=False, default=dict)
    input_fields = db.Column(db.JSON, nullable=False, default=list)
    blank_fields = db.Column(db.JSON, nullable=False, default=list, server_default="[]")
    is_builtin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    replaces_template_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_document_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true(), index=True)
    uploaded_by = db.Column(db.String(128))
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    category = db.relationship("DocumentCategory")
    form_source = db.relationship("CoverageBuilderRewriteFormVersion", foreign_keys=[form_id, form_version])
    line_of_business = db.relationship("LineOfBusiness")
    replaces_template = db.relationship(
        "PolicyRewriteDocumentTemplate",
        remote_side=[id],
        foreign_keys=[replaces_template_id],
    )
    documents = db.relationship(
        "Document",
        foreign_keys="Document.policy_rewrite_document_template_id",
        back_populates="rewrite_template",
    )


class PolicyRewriteTransaction(ReconciliationMixin, db.Model):
    """Financial transactions for an isolated rewrite term."""
    __tablename__ = "policy_rewrite_transactions"
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL', 'PCH', 'PCH_REV')",
            name="ck_policy_rewrite_transactions_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'confirmed')",
            name="ck_policy_rewrite_transactions_status",
        ),
        CheckConstraint(
            "(transaction_type IN ('NBS', 'RWL') AND premium IS NOT NULL AND premium >= 0) OR transaction_type NOT IN ('NBS', 'RWL')",
            name="ck_policy_rewrite_transactions_premium_nonnegative",
        ),
        CheckConstraint(
            "statement_month IS NULL OR statement_month ~ "
            "'^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_policy_rewrite_transactions_statement_month",
        ),
        CheckConstraint(
            "(status = 'pending' AND statement_month IS NULL "
            "AND gross_commission IS NULL AND brokerage_amount IS NULL "
            "AND branch_amount IS NULL AND agent_amount IS NULL) OR "
            "(status = 'confirmed' AND statement_month IS NOT NULL "
            "AND premium IS NOT NULL "
            "AND gross_commission IS NOT NULL AND brokerage_amount IS NOT NULL "
            "AND branch_amount IS NOT NULL AND agent_amount IS NOT NULL)",
            name="ck_policy_rewrite_transaction_financial_readiness",
        ),
        CheckConstraint(
            "(transaction_type IN ('NBS', 'RWL') AND change_id IS NULL AND reversal_of_id IS NULL) OR "
            "(transaction_type = 'PCH' AND change_id IS NOT NULL AND reversal_of_id IS NULL) OR "
            "(transaction_type = 'PCH_REV' AND change_id IS NOT NULL AND reversal_of_id IS NOT NULL)",
            name="ck_rewrite_transaction_owner",
        ),
        db.Index("uq_rewrite_transaction_nbs", "quote_id", unique=True, postgresql_where=db.text("transaction_type IN ('NBS', 'RWL')")),
        db.Index("uq_rewrite_transaction_change", "change_id", "transaction_type", unique=True, postgresql_where=db.text("change_id IS NOT NULL")),
        db.UniqueConstraint(
            "legacy_transaction_id",
            name="uq_policy_rewrite_transactions_legacy_transaction",
        ),
        db.Index(
            "ix_policy_rewrite_transactions_pending",
            "quote_id",
            "effective_date",
            postgresql_where=db.text("status = 'pending'"),
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    legacy_transaction_id = db.Column(db.Integer)
    quote_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    change_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_changes.id", ondelete="RESTRICT"), index=True)
    reversal_of_id = db.Column(db.Integer, db.ForeignKey("policy_rewrite_transactions.id", ondelete="RESTRICT"), unique=True)
    transaction_type = db.Column(db.String(8), nullable=False, default="NBS")
    effective_date = db.Column(db.Date, nullable=False)
    premium = db.Column(db.Numeric(12, 2))
    statement_month = db.Column(db.String(7))
    status = db.Column(db.String(16), nullable=False, default="pending")
    gross_commission = db.Column(db.Numeric(12, 2))
    brokerage_amount = db.Column(db.Numeric(12, 2))
    branch_amount = db.Column(db.Numeric(12, 2))
    agent_amount = db.Column(db.Numeric(12, 2))
    agreement_snapshot = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class PolicyRewriteCertificate(db.Model):
    """Tracked Certificate of Insurance (COI) issued for a rewrite policy term."""
    __tablename__ = "policy_rewrite_certificates"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'superseded', 'cancelled', 'inactive')",
            name="ck_policy_rewrite_certificates_status",
        ),
        CheckConstraint(
            "certificate_kind IN ('commercial_liability')",
            name="ck_policy_rewrite_certificates_kind",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6),
        db.ForeignKey("account.customer_code", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quote_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    certificate_kind = db.Column(
        db.String(32),
        nullable=False,
        default="commercial_liability",
        server_default="commercial_liability",
    )
    status = db.Column(
        db.String(16),
        nullable=False,
        default="active",
        server_default="active",
        index=True,
    )
    certificate_holder_id = db.Column(
        db.Integer,
        db.ForeignKey("additional_interests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    certificate_holder_snapshot = db.Column(db.JSON, nullable=True)
    additional_insured_id = db.Column(
        db.Integer,
        db.ForeignKey("additional_interests.id", ondelete="SET NULL"),
        nullable=True,
    )
    additional_insured_same_as_holder = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=sa.false(),
    )
    additional_insured_snapshot = db.Column(db.JSON, nullable=True)
    description_line1 = db.Column(db.String(500), nullable=True)
    description_line2 = db.Column(db.String(500), nullable=True)
    cancellation_notice_days = db.Column(db.String(16), nullable=True)
    custom_coverages = db.Column(
        db.JSON,
        nullable=False,
        default=list,
        server_default=sa.text("'[]'"),
    )
    broker_fax = db.Column(db.String(64), nullable=True)
    reissued_from_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_certificates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    superseded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_certificates.id", ondelete="SET NULL"),
        nullable=True,
    )
    delivery_email = db.Column(db.String(255), nullable=True)
    delivery_method = db.Column(db.String(32), nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    sent_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    issued_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        server_default=sa.func.now(),
    )
    issued_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes = db.Column(db.Text, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=sa.func.now(),
    )

    quote = db.relationship("PolicyRewriteQuote", foreign_keys=[quote_id])
    document = db.relationship("Document", foreign_keys=[document_id])
    certificate_holder = db.relationship("AdditionalInterest", foreign_keys=[certificate_holder_id])
    additional_insured = db.relationship("AdditionalInterest", foreign_keys=[additional_insured_id])
    issued_by = db.relationship("User", foreign_keys=[issued_by_user_id])
    sent_by = db.relationship("User", foreign_keys=[sent_by_user_id])
