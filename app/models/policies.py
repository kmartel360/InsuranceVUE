"""Core policy identity, terms, transactions, insureds, carriers, and billing ledger."""

from datetime import date
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref

from app.db import utc_now
from app.extensions import db

from .base import ReconciliationMixin, VersionedMixin


class LineOfBusiness(db.Model):
    """A line of business (Auto, Home, Commercial, etc.) used to categorise policies."""
    __tablename__ = "policy_type"  # Keep old table name for DB stability
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False, unique=True)
    # Nullable fallback rate — preferred rate is on CommissionCompanyAgreement.commission_rate
    commission_rate = db.Column(db.Numeric(5, 4), nullable=True)
    # Comma-separated list of raw LOB aliases (e.g. "OAUTB,OAUTO,TENAN") used during import heuristics
    raw_lobs = db.Column(db.String(512), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    # Whether this LOB belongs to personal lines or commercial lines
    business_segment = db.Column(db.String(20), nullable=True)  # 'personal' | 'commercial'
    # Which coverage form applies: 'auto', 'home', 'commercial', 'garage_auto', or NULL (none/generic)
    coverage_type = db.Column(db.String(20), nullable=True)  # 'auto' | 'home' | 'commercial' | 'garage_auto' | None
    # Explicit admin-built CoverageTemplate override for this LOB. Takes priority over
    # coverage_type/name-matching in resolve_coverage_template() and frontend routing.
    coverage_template_id = db.Column(db.Integer, db.ForeignKey("coverage_templates.id", ondelete="SET NULL"), nullable=True)
    coverage_template = db.relationship("CoverageTemplate", foreign_keys=[coverage_template_id])
    coverage_builder_rewrite_form_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_forms.id", ondelete="SET NULL"),
        nullable=True,
    )
    coverage_builder_rewrite_form = db.relationship(
        "CoverageBuilderRewriteForm",
        foreign_keys=[coverage_builder_rewrite_form_id],
    )

    def __repr__(self):
        return f"<LineOfBusiness {self.name}>"


# Backward-compat alias so existing code using Policy_Type still works
Policy_Type = LineOfBusiness


class InsuranceCompany(db.Model):
    __tablename__ = "insurance_company"
    __table_args__ = (
        CheckConstraint(
            "phones IS NULL OR json_typeof(phones) = 'array'",
            name="ck_insurance_company_phones_array",
        ),
        CheckConstraint(
            "emails IS NULL OR json_typeof(emails) = 'array'",
            name="ck_insurance_company_emails_array",
        ),
    )
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(256), nullable=False, unique=True)
    address1 = db.Column(db.String(512))
    address2 = db.Column(db.String(512))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(32))
    phone = db.Column(db.String(32))  # Legacy single phone field (deprecated, use phones JSON)
    phones = db.Column(db.JSON, default=list)  # e.g. [{"type":"office","number":"555-1234"}, ...]
    emails = db.Column(db.JSON, default=list)  # e.g. [{"type":"billing","email":"billing@co"}, ...]
    created_at = db.Column(db.Date, default=date.today)
    # Optional link to a synced Google contact (mirrors AccountMember.google_contact_id)
    google_contact_id = db.Column(
        db.Integer,
        db.ForeignKey('google_contact.id', ondelete='SET NULL'),
        nullable=True,
    )

    google_contact_rel = db.relationship('GoogleContact', foreign_keys=[google_contact_id])

    def __repr__(self):
        return f"<InsuranceCompany {self.name} ({self.id})>"


class ShortRateCancellationTable(db.Model):
    """
    Short rate cancellation table for an insurance company / line of business.

    table_type = 'lookup':
        tiers = [{"day_from": 1, "day_to": 3, "retained_pct": 8}, ...]
        Lookup the tier matching days-in-force → broker retains retained_pct % of premium.

    table_type = 'formula':
        tiers = [
            {"day_from": 1, "day_to": 180, "formula": "pro_rata"},
            {"day_from": 181, "day_to": 270, "formula": "pro_rata_plus_penalty", "penalty_pct": 7},
            ...
        ]
        pro_rata: retained = (days_in_force / 365) * premium
        pro_rata_plus_penalty: retained = pro_rata + (penalty_pct / 100) * premium
    """
    __tablename__ = "short_rate_cancellation_table"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey("insurance_company.id", ondelete="CASCADE"), nullable=False, index=True
    )
    line_of_business_id = db.Column(
        db.Integer, db.ForeignKey("policy_type.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name = db.Column(db.String(200), nullable=False)
    table_type = db.Column(db.String(32), nullable=False, default="lookup")  # 'lookup' | 'formula'
    tiers = db.Column(db.JSON, nullable=False, default=list)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    insurance_company = db.relationship("InsuranceCompany", backref=db.backref("short_rate_tables", lazy="dynamic"))
    line_of_business = db.relationship("LineOfBusiness", backref=db.backref("short_rate_tables", lazy="dynamic"))

    def __repr__(self):
        return f"<ShortRateCancellationTable {self.name} ({self.table_type})>"


class AutoCarrierOffering(db.Model):
    """Per-insurer Ontario Private Passenger Auto coverage, endorsement, and bundle matrix."""

    __tablename__ = "auto_carrier_offering"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    insurance_company_id = db.Column(
        db.Integer,
        db.ForeignKey("insurance_company.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    schema_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    jurisdiction = db.Column(db.String(8), nullable=False, default="ON", server_default="ON")
    product = db.Column(
        db.String(64),
        nullable=False,
        default="private_passenger_auto",
        server_default="private_passenger_auto",
    )
    market_segment = db.Column(
        db.String(32),
        nullable=False,
        default="standard",
        server_default="standard",
    )
    policy_terms_months = db.Column(db.JSON, nullable=False, default=lambda: [12])
    ab_scope = db.Column(
        db.String(32),
        nullable=False,
        default="unverified",
        server_default="unverified",
    )
    ab_death_funeral_coupled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=sa.false(),
    )
    offerings = db.Column(db.JSON, nullable=False, default=list)
    bundles = db.Column(db.JSON, nullable=False, default=list)
    notes = db.Column(db.Text, nullable=True)
    updated_by = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=sa.func.now())
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=sa.func.now(),
    )

    insurance_company = db.relationship(
        "InsuranceCompany",
        backref=db.backref("auto_offering", uselist=False, cascade="all, delete-orphan"),
    )

    def __repr__(self):
        return f"<AutoCarrierOffering company={self.insurance_company_id} ({self.jurisdiction})>"


class Policy(db.Model):
    """Stable identity anchor for a policy across every renewal term.

    One row per renewal chain. `current_term_id` points at whichever
    `PolicyTerm` row is the chain's active/current term.

    The cached display fields below are a denormalized snapshot of the current
    term's data for fast list/search without joining into `policy_term` — they
    are NOT the source of truth and are refreshed by `refresh_cache_from_term()`
    any time `current_term_id` changes (see `create_for_new_term`,
    `attach_renewal_term`, and the post-event sync in
    app/services/policy/policy_event_handler.py).
    """
    __tablename__ = "policy"
    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6), db.ForeignKey("account.customer_code"), nullable=False, index=True
    )
    current_term_id = db.Column(db.Integer, db.ForeignKey("policy_term.id", ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Cached display fields (see class docstring) — denormalized from current_term.
    policy_number = db.Column(db.String(64), nullable=True, index=True)
    insurance_company_id = db.Column(db.Integer, db.ForeignKey("insurance_company.id"), nullable=True)
    line_of_business_id = db.Column(db.Integer, db.ForeignKey("policy_type.id"), nullable=True)
    policy_status = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, nullable=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True)
    writing_user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    # post_update=True breaks the circular FK dependency with PolicyTerm.policy_id
    # (policy.current_term_id -> policy_term.id, policy_term.policy_id -> policy.id):
    # without it SQLAlchemy can't topologically sort the two tables for DELETE
    # ordering and may try to delete the `policy` row while policy_term still
    # references it.
    current_term = db.relationship('PolicyTerm', foreign_keys=[current_term_id], post_update=True)
    insurance_company_rel = db.relationship("InsuranceCompany", foreign_keys=[insurance_company_id])
    line_of_business_rel = db.relationship("LineOfBusiness", foreign_keys=[line_of_business_id])

    def __repr__(self):
        return f"<Policy {self.id} {self.policy_number}>"

    def refresh_cache_from_term(self, term):
        """Refresh the cached display fields from `term` (the new current term)."""
        self.policy_number = term.policy_number
        self.insurance_company_id = term.insurance_company_id
        self.line_of_business_id = term.line_of_business_id
        self.policy_status = term.policy_status
        self.is_active = term.is_active
        self.branch_id = term.branch_id
        self.writing_user_id = term.writing_user_id

    @classmethod
    def create_for_new_term(cls, policy):
        """Create a brand-new identity anchor for `policy` (new business — not
        a renewal of an existing chain). `policy` must be a fully-constructed
        PolicyTerm instance that has NOT yet been added to the session.

        Resolves the circular FK bootstrap (identity needs current_term_id,
        term needs policy_id) in two phases: insert the identity
        first (current_term_id temporarily null), attach+insert the policy,
        then backfill current_term_id.
        """
        identity = cls(client_customer_code=policy.client_customer_code)
        db.session.add(identity)
        db.session.flush()  # materialise identity.id

        policy.policy_id = identity.id
        policy.term_sequence = 0
        db.session.add(policy)
        db.session.flush()  # materialise policy.id

        identity.current_term_id = policy.id
        identity.refresh_cache_from_term(policy)
        return identity

    @classmethod
    def attach_renewal_term(cls, predecessor, new_term):
        """Attach `new_term` (a freshly constructed renewal PolicyTerm, not yet
        added to the session) to the same identity chain as `predecessor`,
        then promote it to the chain's current term.
        """
        new_term.policy_id = predecessor.policy_id
        new_term.term_sequence = (predecessor.term_sequence or 0) + 1
        db.session.add(new_term)
        db.session.flush()  # materialise new_term.id

        identity = predecessor.identity
        identity.current_term_id = new_term.id
        identity.refresh_cache_from_term(new_term)
        return identity


class PolicyTerm(VersionedMixin, db.Model):
    """Main policy term model. Represents a single insurance policy term
    (NBS or RWL). See `Policy` for the stable per-renewal-chain identity row."""
    __tablename__ = "policy_term"
    __table_args__ = (
        CheckConstraint(
            "expiry_date IS NULL OR expiry_date > start_date",
            name="ck_policy_term_expiry_after_start",
        ),
        CheckConstraint(
            "commission_rate IS NULL OR commission_rate BETWEEN 0 AND 1",
            name="ck_policy_term_commission_rate_range",
        ),
        db.Index(
            'ix_policy_unique_active_identity', 'policy_id', unique=True,
            postgresql_where=db.text('is_active = true'),
            sqlite_where=db.text('is_active = true'),
        ),
        db.Index(
            'ix_policy_unique_active_policy_number', 'policy_number', unique=True,
            postgresql_where=db.text('is_active = true'),
            sqlite_where=db.text('is_active = true'),
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    # Foreign key to client by customer_code (external system - PERMANENT)
    client_customer_code = db.Column(
        db.String(6), db.ForeignKey("account.customer_code"), nullable=False, index=True
    )
    policy_number = db.Column(db.String(64), nullable=False, index=True)
    # Links this term into its renewal chain's stable identity (Policy.id).
    policy_id = db.Column(db.Integer, db.ForeignKey("policy.id"), nullable=False, index=True)
    term_sequence = db.Column(db.Integer, nullable=True)  # 0 = original NBS term, 1/2/... = each renewal
    # Foreign key to canonical LineOfBusiness (policy_type.id)
    line_of_business_id = db.Column(
        db.Integer, db.ForeignKey("policy_type.id"), nullable=True
    )
    start_date = db.Column(db.Date, nullable=False, index=True)
    expiry_date = db.Column(db.Date)
    is_renewal = db.Column(db.Boolean, default=False)
    # Explicit term origin: 'NBS' (new business) or 'RWL' (renewal).
    # Authoritative version of is_renewal; used by commission, reporting, and earnings breakdowns.
    # Defaults to 'NBS'; renewal creation in perform_policy_action() overrides to 'RWL'.
    term_type = db.Column(db.String(10), nullable=True, default='NBS')
    premium = db.Column(db.Numeric(12, 2))  # Original policy premium (RWL/NBS)
    latest_premium = db.Column(db.Numeric(12, 2))  # Current active premium (after all PCH/RII changes)
    is_active = db.Column(db.Boolean, default=True)  # False if cancelled without reinstatement
    commission_rate = db.Column(db.Numeric(5, 4))
    # Tracks the last month this policy appeared in a statement reconciliation
    last_statement_date = db.Column(db.Date)
    # Policy lifecycle: active | cancelled | lapsed | non_renewed | expired
    policy_status = db.Column(db.String(20), nullable=False, default='active')
    # Renewal pipeline tracking: pending | contacted | quoted | renewed | lost | non_renewed
    renewal_status = db.Column(db.String(20), nullable=False, default='pending')
    cancellation_date = db.Column(db.Date, nullable=True)  # Effective date for XLC events
    # Timestamp when the policy was officially issued (NULL = still a quote/unissued)
    issued_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    # Mailing address — when mailing_same_as_account is True the address fields below
    # are left null and the UI resolves the address from the owning Account instead,
    # so it never goes stale if the account's address changes later.
    mailing_same_as_account = db.Column(db.Boolean, nullable=False, default=True, server_default='true')
    mailing_address1 = db.Column(db.String(256), nullable=True)
    mailing_address2 = db.Column(db.String(256), nullable=True)
    mailing_city = db.Column(db.String(128), nullable=True)
    mailing_province = db.Column(db.String(64), nullable=True)
    mailing_postal_code = db.Column(db.String(32), nullable=True)

    # Risk address (e.g. principal garaging address for Auto). Same null-when-"same as"
    # convention as mailing address, cascading off the mailing address above.
    risk_same_as_mailing = db.Column(db.Boolean, nullable=False, default=True, server_default='true')
    risk_address1 = db.Column(db.String(256), nullable=True)
    risk_address2 = db.Column(db.String(256), nullable=True)
    risk_city = db.Column(db.String(128), nullable=True)
    risk_province = db.Column(db.String(64), nullable=True)
    risk_postal_code = db.Column(db.String(32), nullable=True)

    @property
    def is_issued(self):
        """True when the policy has been formally issued (issued_at is set)."""
        return self.issued_at is not None

    # Foreign key to insurance company
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey("insurance_company.id"), nullable=True
    )
    
    # Branch tracking (added by migration modify_existing_001)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=True, index=True)
    writing_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    servicing_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    # Link to the AutoPolicy quote this policy was issued from (set at issue time)
    auto_policy_id = db.Column(db.Integer, db.ForeignKey('auto_policy.id', ondelete='SET NULL'), nullable=True, index=True)
    auto_policy_rel = db.relationship('AutoPolicy', foreign_keys=[auto_policy_id], backref=db.backref('issued_policy', uselist=False))

    # Link to the HomePolicy quote this policy was issued from (set at issue time)
    home_policy_id = db.Column(db.Integer, db.ForeignKey('home_policy.id', ondelete='SET NULL'), nullable=True, index=True)
    home_policy_rel = db.relationship('HomePolicy', foreign_keys=[home_policy_id], backref=db.backref('issued_policy', uselist=False))

    insurance_company_rel = db.relationship("InsuranceCompany", foreign_keys=[insurance_company_id])
    line_of_business_rel = db.relationship("LineOfBusiness", foreign_keys=[line_of_business_id])
    # FK to the specific commission agreement used for this policy (nullable for migration)
    commission_agreement_id = db.Column(
        db.Integer, db.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'), nullable=True
    )
    commission_agreement_rel = db.relationship("CommissionCompanyAgreement", foreign_keys=[commission_agreement_id])
    # Actual commission paid to agent 
    actual_commission = db.Column(db.Numeric(12, 2))
    # Cached events JSON: {"events": [...], "is_active": bool, "latest_premium": float}
    events_json = db.Column(db.JSON, nullable=True, default={})

    # Transactions on this policy — see PolicyTransaction.policy's backref
    # (`Policy.transactions`). PolicyEvent (the old mirrored model) was
    # dropped in the Phase C cutover; PolicyTransaction is now canonical.

    @property
    def has_commercial_coverage(self):
        """Check if this policy has a v2 CommercialPolicyCoverage record attached"""
        cached = self.__dict__.get('_has_commercial_coverage')
        if cached is not None:
            return cached
        # Use scalar subquery for efficiency (avoids loading the entire relationship)
        from sqlalchemy import exists, select

        from .legacy_lines import CommercialPolicyCoverage
        return bool(
            db.session.execute(
                select(exists().where(CommercialPolicyCoverage.policy_id == self.id))
            ).scalar()
        )

    def latest_commission(self):
        """Return the latest commission for this policy.

        Priority:
        1. If `actual_commission` is set on the `Policy`, return that (agent's persisted share).
        2. Otherwise sum up `paid_commission()` for each related `PolicyEvent`.
        Returns a float (0.0 on error).
        """
        try:
            if self.actual_commission is not None:
                return float(self.actual_commission)
            total = Decimal("0")
            for ev in getattr(self, "transactions", []) or []:
                try:
                    val = ev.paid_commission()
                    total += Decimal(str(val or 0))
                except Exception:
                    # Ignore individual event failures and continue
                    continue
            return float(total)
        except Exception:
            return 0.0

    def commission_amount(self):
        """Calculate gross commission: premium × commission_rate"""
        try:
            premium = self.latest_premium or self.premium or Decimal("0")
            rate = self.commission_rate or Decimal("0")
            return float(premium * rate)
        except Exception:
            return 0.0

    def paid_commission(self, share=0.65):
        """Calculate agent's share of commission (default 65%)"""
        try:
            if self.actual_commission is not None:
                return float(self.actual_commission)
            return self.commission_amount() * float(share)
        except Exception:
            return 0.0

    def __repr__(self):
        return f"<PolicyTerm {self.policy_number} {self.start_date} - {self.expiry_date}>"

    # Named insureds on this policy
    policy_insureds = db.relationship('PolicyInsured', back_populates='policy', cascade='all, delete-orphan')

    # Backref to the stable identity row this term belongs to. passive_deletes=True
    # prevents SQLAlchemy from nulling policy_id (NOT NULL) on sibling terms when
    # the identity row is deleted in the same flush as its only term (e.g. deleting
    # a never-issued quote) — matches the pattern used on PolicyTransaction.policy.
    identity = db.relationship('Policy', foreign_keys=[policy_id], backref=sa_backref('terms', passive_deletes=True))


class PolicyInsured(db.Model):
    """
    Junction table: which AccountMember(s) are named on a specific Policy.
    role='named_insured' — the primary policy owner(s)
    role='secondary_insured' — e.g. a co-owner or additional named insured
    (unrelated to the standalone AdditionalInterest table — mortgagees/
    lienholders/loss payees are not AccountMembers).
    """
    __tablename__ = 'policy_insureds'

    id        = db.Column(db.Integer, primary_key=True)
    policy_id = db.Column(db.Integer, db.ForeignKey('policy_term.id',     ondelete='CASCADE'), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey('account_members.id', ondelete='CASCADE'), nullable=False, index=True)
    role      = db.Column(db.String(32), nullable=False, default='named_insured')  # 'named_insured' | 'secondary_insured'

    __table_args__ = (
        db.UniqueConstraint('policy_id', 'member_id', name='uq_policy_insured'),
    )

    policy = db.relationship('PolicyTerm',     back_populates='policy_insureds')
    member = db.relationship('AccountMember',  back_populates='policy_insureds')

    def __repr__(self):
        return f"<PolicyInsured policy={self.policy_id} member={self.member_id} role={self.role}>"


class AdditionalInterest(db.Model):
    """Third-party certificate/binder interests: mortgagees, lienholders, certificate holders."""
    __tablename__ = "additional_interests"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(256), nullable=False)
    address1 = db.Column(db.String(512))
    address2 = db.Column(db.String(512))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(32))
    created_at = db.Column(db.Date, default=date.today)

    def __repr__(self):
        return f"<AdditionalInterest {self.name} ({self.id})>"


class PolicyTransaction(ReconciliationMixin, db.Model):
    """
    Immutable financial ledger entry for a policy. One row per premium-bearing event.
    Replaces PolicyEvent as the canonical financial record.

    status lifecycle:
      pending   → asset change recorded, premium not yet confirmed from insurer
      confirmed → issued policy + known premium (zero valid) + statement_month;
                  NRW/LAP confirm without financial inputs or allocations
      paid      → commission paid out to agent (future payroll integration)
    """
    __tablename__ = 'policy_transactions'
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL', 'PCH', 'XLC', 'REI', 'RII', "
            "'REW', 'NRW', 'LAP', 'PAD')",
            name="ck_policy_transactions_type_supported",
        ),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'paid')",
            name="ck_policy_transactions_status_supported",
        ),
        CheckConstraint(
            "start_date IS NULL OR expiry_date IS NULL OR expiry_date > start_date",
            name="ck_policy_transactions_expiry_after_start",
        ),
        CheckConstraint(
            "commission_rate IS NULL OR commission_rate BETWEEN 0 AND 1",
            name="ck_policy_transactions_commission_rate_range",
        ),
        CheckConstraint(
            "statement_month IS NULL OR statement_month ~ "
            "'^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_policy_transactions_statement_month",
        ),
    )

    # Transaction type codes mirror legacy PolicyEvent
    TRANSACTION_TYPES = ('NBS', 'RWL', 'PCH', 'XLC', 'REI', 'RII', 'REW', 'NRW', 'LAP', 'PAD')

    id                      = db.Column(db.Integer, primary_key=True)
    policy_id               = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='CASCADE'), nullable=False, index=True)
    client_customer_code    = db.Column(db.String(6), db.ForeignKey('account.customer_code', ondelete='SET NULL'), nullable=True, index=True)
    policy_number           = db.Column(db.String(64), index=True)
    transaction_type        = db.Column(db.String(32), nullable=False)
    transaction_category    = db.Column(db.String(20), nullable=True, index=True)  # inception|endorsement|reinstatement|cancellation|non_renewal
    transaction_date        = db.Column(db.Date, nullable=True)   # when the broker actioned the change
    start_date              = db.Column(db.Date, nullable=True)
    expiry_date             = db.Column(db.Date, nullable=True)

    # Financial fields — nullable when status='pending' (asset change, awaiting insurer premium)
    premium                 = db.Column(db.Numeric(12, 2), nullable=True)
    commission_rate         = db.Column(db.Numeric(5, 4), nullable=True)
    gross_commission        = db.Column(db.Numeric(12, 2), nullable=True)  # premium × commission_rate
    actual_commission       = db.Column(db.Numeric(12, 2), nullable=True)  # agent's share (denormalised from allocation)

    # Statement reconciliation
    statement_date          = db.Column(db.Date, nullable=True)   # when insurer confirmed/paid
    statement_month         = db.Column(db.String(7), nullable=True, index=True)  # YYYY-MM

    # Lifecycle status
    status                  = db.Column(db.String(20), nullable=False, default='confirmed', index=True)
    # pending   = asset change recorded, no premium yet
    # confirmed = issued + known premium + statement month; NRW/LAP are nonfinancial
    # paid      = agent commission paid out

    # Agreement and context
    line_of_business_id     = db.Column(db.Integer, db.ForeignKey('policy_type.id'), nullable=True)
    insurance_company_id    = db.Column(db.Integer, db.ForeignKey('insurance_company.id'), nullable=True)
    commission_agreement_id = db.Column(db.Integer, db.ForeignKey('commission_company_agreements.id', ondelete='SET NULL'), nullable=True)
    branch_id               = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True, index=True)
    writing_user_id         = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    processed_by_user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    notes                   = db.Column(db.Text, nullable=True)
    deleted_at              = db.Column(db.Date, nullable=True)
    created_at              = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at              = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    # Relationships
    policy                  = db.relationship('PolicyTerm', backref=sa_backref('transactions', passive_deletes=True), foreign_keys=[policy_id])
    line_of_business_rel    = db.relationship('LineOfBusiness', foreign_keys=[line_of_business_id])
    insurance_company_rel   = db.relationship('InsuranceCompany', foreign_keys=[insurance_company_id])
    commission_agreement_rel = db.relationship('CommissionCompanyAgreement', foreign_keys=[commission_agreement_id])
    branch_rel              = db.relationship('Branch', foreign_keys=[branch_id])
    writing_user_rel        = db.relationship('User', foreign_keys=[writing_user_id])

    allocations             = db.relationship('CommissionAllocation', back_populates='transaction', cascade='all, delete-orphan')

    @property
    def is_pending(self):
        return self.status == 'pending'

    def agent_allocation(self):
        return next((a for a in self.allocations if a.recipient_type == 'agent'), None)

    def __repr__(self):
        return f'<PolicyTransaction {self.policy_number} {self.transaction_type} {self.status}>'


class BillingLedger(db.Model):
    """
    Transaction-level financial ledger entries.

    Financially ready policy transactions generate COMMISSION_EARNED entries.
    Historical premium/remittance entries and subsequent cash movements remain
    available for reporting and reconciliation.

    Signed amounts: positive = normal, negative = reversal / cancellation.
    """
    __tablename__ = 'billing_ledger'
    __table_args__ = (
        CheckConstraint(
            "statement_month IS NULL OR statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_billing_ledger_statement_month",
        ),
    )

    # Valid entry_type values
    ENTRY_TYPES = (
        'PREMIUM_RECEIVABLE',
        'PREMIUM_RECEIVED',
        'REMITTANCE_DUE',
        'REMITTANCE_PAID',
        'COMMISSION_EARNED',
        'COMMISSION_RECEIVED',
    )

    id = db.Column(db.Integer, primary_key=True)

    # Source links
    policy_id = db.Column(
        db.Integer, db.ForeignKey('policy_term.id', ondelete='CASCADE'),
        nullable=False, index=True
    )
    policy_event_id = db.Column(
        db.Integer, db.ForeignKey('policy_transactions.id'),
        nullable=True, index=True
    )
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey('insurance_company.id', ondelete='SET NULL'),
        nullable=True
    )

    entry_type = db.Column(db.String(30), nullable=False)
    # Signed: positive for normal entries, negative for reversals/cancellations
    amount = db.Column(db.Numeric(12, 2), nullable=False)

    entry_date = db.Column(db.Date, nullable=False, index=True)
    statement_month = db.Column(db.String(7), nullable=True, index=True)  # YYYY-MM
    reconciled = db.Column(db.Boolean, nullable=False, default=False)
    notes = db.Column(db.String(512), nullable=True)
    
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    created_by = db.Column(
        db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )

    # Relationships
    policy = db.relationship('PolicyTerm', backref=sa_backref('ledger_entries', passive_deletes=True), foreign_keys=[policy_id])
    policy_event_rel = db.relationship('PolicyTransaction', backref='ledger_entries', foreign_keys=[policy_event_id])
    insurance_company_rel = db.relationship('InsuranceCompany', foreign_keys=[insurance_company_id])

    def __repr__(self):
        return f'<BillingLedger {self.entry_type} {self.amount} policy={self.policy_id}>'
