"""Insurance catalog models: lines of business, carriers, short-rate tables, carrier offerings, and additional interests."""

from datetime import date

import sqlalchemy as sa
from sqlalchemy import CheckConstraint

from app.db import utc_now
from app.extensions import db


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


class UnderwritingManual(db.Model):
    """Managed insurer underwriting manual PDF used by the Broker AI Assistant."""
    __tablename__ = "underwriting_manuals"
    __table_args__ = (
        CheckConstraint(
            "line_category IN ('personal_auto', 'property', 'commercial_auto', 'commercial_property', 'other')",
            name="ck_underwriting_manuals_line_category",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    insurance_company_id = db.Column(
        db.Integer,
        db.ForeignKey("insurance_company.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    carrier_name = db.Column(db.String(128), nullable=False, index=True)
    line_category = db.Column(
        db.String(32),
        nullable=False,
        default="personal_auto",
        server_default="personal_auto",
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    edition = db.Column(db.String(64), nullable=True)
    effective_date = db.Column(db.Date, nullable=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_size = db.Column(db.Integer, nullable=True)
    page_count = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    chunk_count = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=sa.true(),
        index=True,
    )
    notes = db.Column(db.Text, nullable=True)
    uploaded_by = db.Column(db.String(128), nullable=True)
    last_indexed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        server_default=sa.func.now(),
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=sa.func.now(),
    )

    insurance_company = db.relationship("InsuranceCompany", foreign_keys=[insurance_company_id])

    def __repr__(self):
        return f"<UnderwritingManual {self.carrier_name} ({self.line_category}): {self.title}>"
