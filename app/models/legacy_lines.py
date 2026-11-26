"""Legacy Auto, Home, and Commercial v2 coverage models."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db
from .base import VersionedMixin


class CommercialPolicyCoverage(VersionedMixin, db.Model):
    """Standalone v2 commercial coverage record (richer successor to CommercialCoverage).

    See COMMERCIAL_COVERAGE_MODULE_PLAN.md — not wired into any production flow yet.
    Fully admin-configurable: every tab on the Commercial Coverage v2 page is a
    TemplateSection the admin composes (via the same CoverageTemplate/FormComponent
    builder used by the Commercial Application wizard) — there are no hardcoded
    coverage categories. Property is the one structural exception: it lives in the
    related CommercialPolicyCoverageLocation table (multi-location support) and is
    rendered via the 'property_locations' section_type instead of a flat field schema.
    """
    __tablename__ = "commercial_policy_coverage"
    __table_args__ = (
        db.UniqueConstraint('policy_id', name='commercial_policy_coverage_policy_id_key'),
    )

    id = db.Column(db.Integer, primary_key=True)
    # nullable stub until the Future/Integration phase, mirrors AutoPolicy.linked_policy_id
    policy_id = db.Column(db.Integer, db.ForeignKey("policy_term.id", ondelete="SET NULL"), nullable=True, index=True)
    client_customer_code = db.Column(db.String(6), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="draft")  # draft | confirmed

    # The CoverageTemplate whose section_config.steps defines this record's standard
    # (non-specialty) tabs — resolved automatically from the policy's LineOfBusiness
    # at creation time (see app.services.commercial_coverage_v2.coverage_template_resolver),
    # but may be overridden manually.
    application_type_id = db.Column(db.Integer, db.ForeignKey("coverage_templates.id", ondelete="SET NULL"), nullable=True)

    # Business profile
    description_of_operations = db.Column(db.String(512))
    construction_type = db.Column(db.String(100))
    year_built = db.Column(db.Integer)
    square_footage = db.Column(db.Integer)
    number_of_employees = db.Column(db.Integer)
    occupancy_type = db.Column(db.String(100))
    sprinklered = db.Column(db.Boolean)

    # Generic flat field-key store for every admin-defined coverage section/tab —
    # mirrors CommercialApplication.form_data. Every TemplateSection the admin wires
    # into this record's CoverageTemplate (application_type_id) — or attaches ad hoc
    # as a "specialty" step — renders via DynamicStep.vue bound to this same object;
    # field keys come from each FormComponent's field_schema and are assumed globally
    # unique, same convention as the commercial application wizard. Nothing here is
    # pre-built: the admin creates FormComponents/TemplateSections/CoverageTemplates
    # via the template-management builder, and this column just stores whatever
    # fields those sections end up defining.
    coverage_data = db.Column(db.JSON, nullable=True)

    # Specialty tabs inserted on top of the standard application_type steps.
    # attached_specialty_steps: [{"step_id": int, "name": str}, ...]  (order = insertion order)
    # Field data for specialty steps lives in the same `coverage_data` blob as everything else.
    attached_specialty_steps = db.Column(db.JSON, nullable=True)

    insurance_company_id = db.Column(db.Integer, db.ForeignKey("insurance_company.id"), nullable=True)
    insurance_company_rel = db.relationship("InsuranceCompany", foreign_keys=[insurance_company_id])

    policy = db.relationship("PolicyTerm", backref=db.backref("policy_coverage_v2", uselist=False))
    application_type = db.relationship("CoverageTemplate", foreign_keys=[application_type_id])

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    locations = db.relationship(
        "CommercialPolicyCoverageLocation",
        backref="coverage",
        order_by="CommercialPolicyCoverageLocation.order_position",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<CommercialPolicyCoverage {self.id} policy_id={self.policy_id}>"


class CommercialPolicyCoverageLocation(db.Model):
    """One property location row for a CommercialPolicyCoverage.

    Numbered by order_position so the template system can resolve them as
    commercial_coverage_location_1..N pseudo-tables, mirroring auto_vehicle_1..8.
    """
    __tablename__ = "commercial_policy_coverage_location"

    id = db.Column(db.Integer, primary_key=True)
    coverage_id = db.Column(db.Integer, db.ForeignKey("commercial_policy_coverage.id", ondelete="CASCADE"), nullable=False, index=True)
    order_position = db.Column(db.Integer, nullable=False, default=0)

    address_line1 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    province = db.Column(db.String(50))
    postal_code = db.Column(db.String(10))

    # Property — form/options
    broad_form_all_risk = db.Column(db.Boolean, default=False)
    named_perils = db.Column(db.Boolean, default=False)
    actual_cash_value = db.Column(db.Boolean, default=False)
    replacement_cost = db.Column(db.Boolean, default=False)
    delete_same_site_clause = db.Column(db.Boolean, default=False)
    sewer_backup = db.Column(db.Boolean, default=False)
    flood = db.Column(db.Boolean, default=False)
    earthquake = db.Column(db.Boolean, default=False)
    blanket_coverage = db.Column(db.Boolean, default=False)
    stated_amount_waiver = db.Column(db.Boolean, default=False)
    bylaws = db.Column(db.Boolean, default=False)
    extension_endorsement = db.Column(db.Boolean, default=False)

    # Property — building
    building_coverage = db.Column(db.Boolean, default=False)
    building_deductible = db.Column(db.Numeric(12, 2))
    building_coinsurance = db.Column(db.String(10))
    building_limit = db.Column(db.Numeric(12, 2))

    # Property — contents
    contents_coverage = db.Column(db.Boolean, default=False)
    contents_deductible = db.Column(db.Numeric(12, 2))
    equipment_limit = db.Column(db.Numeric(12, 2))
    tenants_improvements_limit = db.Column(db.Numeric(12, 2))
    stock_acv_limit = db.Column(db.Numeric(12, 2))
    customers_goods_limit = db.Column(db.Numeric(12, 2))
    contents_total = db.Column(db.Numeric(12, 2))

    # Property — condo
    condo_coverage = db.Column(db.Boolean, default=False)
    condo_a_deductible = db.Column(db.Numeric(12, 2))
    condo_a_limit = db.Column(db.Numeric(12, 2))
    condo_b_deductible = db.Column(db.Numeric(12, 2))
    condo_b_limit = db.Column(db.Numeric(12, 2))
    condo_c_deductible = db.Column(db.Numeric(12, 2))
    condo_c_limit = db.Column(db.Numeric(12, 2))

    # Property — EDP (electronic data processing)
    edp_coverage = db.Column(db.Boolean, default=False)
    edp_deductible = db.Column(db.Numeric(12, 2))
    edp_limit = db.Column(db.Numeric(12, 2))
    off_premises_laptops = db.Column(db.Boolean, default=False)
    number_of_laptops = db.Column(db.Integer)
    laptop_value = db.Column(db.Numeric(12, 2))

    # Property — sign floater
    sign_floater = db.Column(db.Boolean, default=False)
    sign_floater_deductible = db.Column(db.Numeric(12, 2))
    sign_floater_limit = db.Column(db.Numeric(12, 2))

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<CommercialPolicyCoverageLocation {self.id} coverage_id={self.coverage_id} pos={self.order_position}>"


class CommercialCoverageChangeLog(db.Model):
    """Before/after snapshot per coverage change — mirrors AutoChangeLog."""
    __tablename__ = "commercial_coverage_change_log"

    id = db.Column(db.Integer, primary_key=True)
    coverage_id = db.Column(db.Integer, db.ForeignKey("commercial_policy_coverage.id", ondelete="CASCADE"), nullable=False, index=True)
    effective_date = db.Column(db.Date, nullable=False)
    change_types = db.Column(db.JSON)  # list of strings, e.g. ["location_add", "liability_change"]
    before_state = db.Column(db.JSON)  # full snapshot: all category data + locations
    after_state = db.Column(db.JSON)  # full snapshot after change
    change_summary = db.Column(db.JSON)  # [{"section":"Location 1","field":"Building Limit","before":"$500,000","after":"$750,000"}]
    notes = db.Column(db.Text)
    requested_by = db.Column(db.String(255))
    change_document_id = db.Column(db.Integer, db.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    linked_policy_event_id = db.Column(db.Integer, db.ForeignKey("policy_transactions.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    coverage = db.relationship("CommercialPolicyCoverage", backref=db.backref("change_logs", cascade="all, delete-orphan"))

    def __repr__(self):
        return f"<CommercialCoverageChangeLog {self.id} coverage_id={self.coverage_id}>"


class HomePolicy(VersionedMixin, db.Model):
    """
    Standalone pre-bind quote shell for the Home Policy module (mirrors AutoPolicy —
    see design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md). Once bound
    (policy_status != 'quote'), linked_policy_id points at the real PolicyTerm and
    financial/status fields are locked — see app/api/home_policy/policies.py.
    """
    __tablename__ = 'home_policy'

    id                    = db.Column(db.Integer, primary_key=True)
    policy_number         = db.Column(db.String(64), nullable=False, index=True)
    insured_name          = db.Column(db.String(255), nullable=False)
    insurer_name          = db.Column(db.String(255))
    insurance_company_id  = db.Column(db.Integer, db.ForeignKey('insurance_company.id', ondelete='SET NULL'), nullable=True)
    broker_name           = db.Column(db.String(255))
    broker_branch         = db.Column(db.String(100))
    start_date            = db.Column(db.Date, nullable=False)
    expiry_date           = db.Column(db.Date)
    premium               = db.Column(db.Numeric(12, 2))
    policy_status         = db.Column(db.String(20), nullable=False, default='active')  # quote | active | cancelled | expired
    notes                 = db.Column(db.Text)
    linked_policy_id      = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='SET NULL'), nullable=True)
    client_customer_code  = db.Column(db.String(6), nullable=True)
    # Branch tracking for RBAC scoping (mirrors AutoPolicy.branch_id — set from the
    # writing agent's branch at creation; see app/api/home_policy/policies.py:_resolve_branch_id).
    branch_id             = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True, index=True)
    created_at            = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at            = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    branch_rel  = db.relationship('Branch', foreign_keys=[branch_id])
    change_logs = db.relationship('HomePolicyChangeLog', back_populates='policy', cascade='all, delete-orphan', lazy='dynamic')

    def __repr__(self):
        return f'<HomePolicy {self.policy_number}>'


class HomePolicyDetail(db.Model):
    """
    Structured home insurance coverage record. One-to-one with HomePolicy.

    policy_type drives which coverage sections are applicable:
      homeowner  → dwelling + detached structures + contents + liability + additional living
      condo      → contents + improvements + loss assessment + liability + additional living
      tenant     → contents + liability + additional living (no dwelling)

    Carrier-specific endorsements (sewer backup, overland water, earthquake, etc.)
    are stored as a JSON array since availability varies by insurer.
    """
    __tablename__ = 'home_policy_details'

    id                      = db.Column(db.Integer, primary_key=True)
    home_policy_id          = db.Column(db.Integer, db.ForeignKey('home_policy.id', ondelete='CASCADE'), nullable=False, unique=True, index=True)
    policy_type             = db.Column(db.String(20), nullable=False)  # homeowner | condo | tenant

    # Risk location
    risk_address            = db.Column(db.String(256), nullable=True)
    risk_city               = db.Column(db.String(100), nullable=True)
    risk_province           = db.Column(db.String(2), nullable=True, default='ON')
    risk_postal_code        = db.Column(db.String(10), nullable=True)
    year_built              = db.Column(db.Integer, nullable=True)
    construction_type       = db.Column(db.String(50), nullable=True)   # frame | brick | concrete
    roof_type               = db.Column(db.String(50), nullable=True)
    roof_year               = db.Column(db.Integer, nullable=True)
    square_footage          = db.Column(db.Integer, nullable=True)
    num_stories             = db.Column(db.Integer, nullable=True)
    occupancy_type          = db.Column(db.String(30), nullable=True)   # owner_occupied | tenant_occupied | seasonal

    # Dwelling (homeowner only)
    dwelling_limit          = db.Column(db.Numeric(12, 2), nullable=True)
    detached_structures     = db.Column(db.Numeric(12, 2), nullable=True)

    # Condo-specific
    improvements_limit      = db.Column(db.Numeric(12, 2), nullable=True)
    loss_assessment         = db.Column(db.Numeric(12, 2), nullable=True)
    unit_owners_protection  = db.Column(db.Boolean, nullable=True)

    # Common to all three types
    contents_limit          = db.Column(db.Numeric(12, 2), nullable=True)
    contents_deductible     = db.Column(db.Numeric(10, 2), nullable=True)
    liability_limit         = db.Column(db.Numeric(12, 2), nullable=True)
    additional_living       = db.Column(db.Numeric(12, 2), nullable=True)
    all_risk_contents       = db.Column(db.Boolean, nullable=False, default=False)  # True = all-risk, False = named perils

    # Deductibles
    all_peril_deductible    = db.Column(db.Numeric(10, 2), nullable=True)

    # Mortgagee / loss payee
    mortgagee_name          = db.Column(db.String(255), nullable=True)
    mortgagee_address       = db.Column(db.String(255), nullable=True)

    # Carrier-specific endorsements (varies by insurer)
    # [{"code": "SEWER_BU", "label": "Sewer Backup", "limit": 50000, "deductible": 500}, ...]
    endorsements            = db.Column(db.JSON, nullable=True, default=list)

    created_at              = db.Column(db.Date, default=date.today)
    updated_at              = db.Column(db.Date, default=date.today, onupdate=date.today)

    policy                  = db.relationship('HomePolicy', backref=db.backref('detail', uselist=False, cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<HomePolicyDetail {self.policy_type} home_policy={self.home_policy_id}>'


class HomePolicyChangeLog(db.Model):
    """
    Tracked change to a HomePolicyDetail row: full before/after snapshot + diff summary.
    HomePolicyDetail is a single flat row per policy (no child-row collections like Auto),
    so there's nothing to supersede — undo just re-applies before_state onto the row.
    """
    __tablename__ = 'home_policy_change_log'

    id                      = db.Column(db.Integer, primary_key=True)
    home_policy_id          = db.Column(db.Integer, db.ForeignKey('home_policy.id', ondelete='CASCADE'), nullable=False, index=True)
    effective_date          = db.Column(db.Date, nullable=False)
    before_state            = db.Column(db.JSON)  # full HomePolicyDetail snapshot before
    after_state             = db.Column(db.JSON)  # full HomePolicyDetail snapshot after
    change_summary          = db.Column(db.JSON)  # [{"field": "...", "before": "...", "after": "..."}]
    notes                   = db.Column(db.Text)
    requested_by            = db.Column(db.String(255))
    # financial fields — nullable, filled at change time or updated later
    premium_change          = db.Column(db.Numeric(10, 2), nullable=True)
    premium_type            = db.Column(db.String(20), nullable=True)  # endorsement|discount|surcharge|correction|renewal|new_business
    premium_notes           = db.Column(db.Text, nullable=True)
    change_document_id      = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True)
    linked_policy_event_id  = db.Column(db.Integer, db.ForeignKey('policy_transactions.id'), nullable=True)
    created_at              = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    policy                  = db.relationship('HomePolicy', back_populates='change_logs')

    def __repr__(self):
        return f'<HomePolicyChangeLog home_policy={self.home_policy_id} {self.effective_date}>'


class AutoPolicy(VersionedMixin, db.Model):
    __tablename__ = 'auto_policy'

    id               = db.Column(db.Integer, primary_key=True)
    policy_number    = db.Column(db.String(64), nullable=False, index=True)
    insured_name     = db.Column(db.String(255), nullable=False)
    insurer_name     = db.Column(db.String(255))
    insurance_company_id = db.Column(db.Integer, db.ForeignKey('insurance_company.id', ondelete='SET NULL'), nullable=True)
    broker_name      = db.Column(db.String(255))
    broker_branch    = db.Column(db.String(100))
    start_date       = db.Column(db.Date, nullable=False)
    expiry_date      = db.Column(db.Date)
    premium          = db.Column(db.Numeric(12, 2))
    policy_status    = db.Column(db.String(20), nullable=False, default='active')  # quote | active | cancelled | expired
    notes            = db.Column(db.Text)
    # nullable stubs for future integration
    linked_policy_id       = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='SET NULL'), nullable=True)
    client_customer_code   = db.Column(db.String(6), nullable=True)
    # Branch tracking for RBAC scoping (mirrors PolicyTerm.branch_id — set from the
    # writing agent's branch at creation; see app/api/auto_policy/policies.py:_resolve_branch_id).
    branch_id        = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='SET NULL'), nullable=True, index=True)
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    branch_rel   = db.relationship('Branch', foreign_keys=[branch_id])
    vehicles     = db.relationship('AutoVehicle', back_populates='policy', cascade='all, delete-orphan', lazy='dynamic')
    drivers      = db.relationship('AutoDriver', back_populates='policy', cascade='all, delete-orphan', lazy='dynamic')
    change_logs  = db.relationship('AutoChangeLog', back_populates='policy', cascade='all, delete-orphan', lazy='dynamic')


class AutoVehicle(db.Model):
    __tablename__ = 'auto_vehicle'

    id               = db.Column(db.Integer, primary_key=True)
    auto_policy_id   = db.Column(db.Integer, db.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False, index=True)
    vehicle_uuid     = db.Column(db.String(36), nullable=False, default=lambda: str(__import__('uuid').uuid4()))
    year             = db.Column(db.Integer, nullable=False)
    make             = db.Column(db.String(100), nullable=False)
    model            = db.Column(db.String(100), nullable=False)
    trim             = db.Column(db.String(100))
    vin              = db.Column(db.String(17))
    plate            = db.Column(db.String(15))
    use_code         = db.Column(db.String(20))  # pleasure | commute | business | farm
    annual_km        = db.Column(db.Integer)
    purchase_price   = db.Column(db.Numeric(12, 2))
    purchase_date    = db.Column(db.Date)
    purchase_condition = db.Column(db.String(10))  # new | used
    km_at_purchase   = db.Column(db.Integer)
    lienholder_name    = db.Column(db.String(255))
    lienholder_address = db.Column(db.String(255))
    lienholder_city    = db.Column(db.String(100))
    lienholder_province = db.Column(db.String(50))
    lienholder_postal  = db.Column(db.String(10))
    added_date       = db.Column(db.Date, nullable=False)
    removed_date     = db.Column(db.Date)  # null = still active
    # provenance — which AutoChangeLog added/removed this vehicle (null = predates this feature)
    created_in_change_log_id = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)
    removed_in_change_log_id = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)
    # ownership / usage
    km_one_way       = db.Column(db.Integer)          # km one-way to work
    business_km      = db.Column(
        db.Integer, nullable=False, default=0, server_default=db.text("0")
    )                                                  # annual business kilometres
    ownership        = db.Column(db.String(20))       # owned | leased | financed
    is_commercial    = db.Column(db.Boolean, nullable=False, default=False)
    use_class        = db.Column(db.Integer)          # 35 | 36 | 44
    pleasure_pct     = db.Column(db.Numeric(5, 2))
    business_pct     = db.Column(db.Numeric(5, 2))
    normal_radius    = db.Column(db.Integer)
    max_radius       = db.Column(db.Integer)
    gvw              = db.Column(db.Integer)          # gross vehicle weight kg
    # Applied Rating Services class/star rating from the carrier quote
    class_rating     = db.Column(db.String(10))   # e.g. "01"
    liability_star   = db.Column(db.String(5))    # e.g. "2"
    collision_star   = db.Column(db.String(5))    # e.g. "2"
    quoted_premium   = db.Column(db.Numeric(12, 2))  # vehicle total from last Applied quote; allowed to go stale
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    policy    = db.relationship('AutoPolicy', back_populates='vehicles')
    coverages = db.relationship('AutoVehicleCoverage', back_populates='vehicle', cascade='all, delete-orphan')

    __table_args__ = (db.Index('ix_auto_vehicle_policy_active', 'auto_policy_id', 'removed_date'),)


class AutoVehicleCoverage(db.Model):
    __tablename__ = 'auto_vehicle_coverage'

    id               = db.Column(db.Integer, primary_key=True)
    auto_vehicle_id  = db.Column(db.Integer, db.ForeignKey('auto_vehicle.id', ondelete='CASCADE'), nullable=False, index=True)
    # coverage_code: tpl | accident_benefits | dcpd | uninsured | collision | comprehensive | all_perils | specified_perils | loss_of_use | opcf27
    coverage_code    = db.Column(db.String(30), nullable=False)
    limit_amount     = db.Column(db.Numeric(12, 2))
    deductible       = db.Column(db.Numeric(10, 2))
    is_waived        = db.Column(db.Boolean, nullable=False, default=False)
    endorsements     = db.Column(db.JSON)  # [{"code":"OPCF43","label":"Waiver of Depreciation"}, ...]
    notes            = db.Column(db.Text)   # JSON for accident_benefits options; free text otherwise
    # provenance — which AutoChangeLog created/superseded this row (null = predates this feature, or still current)
    created_in_change_log_id    = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)
    superseded_in_change_log_id = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)

    vehicle = db.relationship('AutoVehicle', back_populates='coverages')

    # Only one *current* (non-superseded) row per vehicle+code — history rows may repeat both.
    __table_args__ = (
        db.Index(
            'uq_auto_vehicle_coverage_current', 'auto_vehicle_id', 'coverage_code',
            unique=True, postgresql_where=db.text('superseded_in_change_log_id IS NULL'),
        ),
    )


class AutoDriver(db.Model):
    __tablename__ = 'auto_driver'

    id                    = db.Column(db.Integer, primary_key=True)
    auto_policy_id        = db.Column(db.Integer, db.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False, index=True)
    first_name            = db.Column(db.String(100), nullable=False)
    last_name             = db.Column(db.String(100), nullable=False)
    date_of_birth         = db.Column(db.Date)
    gender                = db.Column(db.String(16))
    marital_status        = db.Column(db.String(20))
    licence_number        = db.Column(db.String(20))
    licence_province      = db.Column(db.String(5), default='ON')
    licence_class         = db.Column(db.String(10))  # G | G2 | G1 | M
    g1_date               = db.Column(db.Date)
    g2_date               = db.Column(db.Date)
    g_date                = db.Column(db.Date)
    drivers_training      = db.Column(db.Boolean, nullable=False, default=False)
    years_licensed        = db.Column(db.Integer)
    role                  = db.Column(db.String(20))  # principal | occasional | excluded
    principal_vehicle_id  = db.Column(db.Integer, db.ForeignKey('auto_vehicle.id', ondelete='SET NULL'), nullable=True)
    added_date            = db.Column(db.Date, nullable=False)
    removed_date          = db.Column(db.Date)  # null = still on policy
    # provenance — which AutoChangeLog added/removed this driver (null = predates this feature)
    created_in_change_log_id = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)
    removed_in_change_log_id = db.Column(db.Integer, db.ForeignKey('auto_change_log.id', ondelete='SET NULL'), nullable=True, index=True)
    # history / background
    convictions           = db.Column(db.JSON)   # [{date, conviction_type, severity}]
    claims                = db.Column(db.JSON)   # [{date, at_fault, description}]
    lapses                = db.Column(db.JSON)   # [{date, duration_months, description, reinstate_date}]
    suspensions           = db.Column(db.JSON)
    vehicle_assignments   = db.Column(db.JSON)   # [{vehicle_key: vehicle_uuid, role}]; NULL retains legacy semantics
    occupation            = db.Column(db.String(100))
    relationship          = db.Column(db.String(50))  # Self | Spouse | Child | Parent | Other
    retired               = db.Column(db.Boolean, nullable=False, default=False)
    continuously_insured_since = db.Column(db.Date)
    current_company_since = db.Column(db.Date)
    current_carrier       = db.Column(db.String(255))
    # Identity resolution only — this driver row keeps its own independently
    # versioned identity fields (see design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md).
    # RESTRICT (not CASCADE/SET NULL): a member can never be hard-deleted
    # while any driver row (active or historical) still points at them —
    # enforced primarily by the application-layer guard in
    # delete_member_global(), this FK is defense-in-depth.
    member_id             = db.Column(db.Integer, db.ForeignKey('account_members.id', ondelete='RESTRICT'), nullable=False, index=True)
    created_at            = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at            = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    policy            = db.relationship('AutoPolicy', back_populates='drivers')
    principal_vehicle = db.relationship('AutoVehicle', foreign_keys=[principal_vehicle_id])
    member            = db.relationship('AccountMember', back_populates='policy_drivers')


class AutoChangeLog(db.Model):
    __tablename__ = 'auto_change_log'

    id                      = db.Column(db.Integer, primary_key=True)
    auto_policy_id          = db.Column(db.Integer, db.ForeignKey('auto_policy.id', ondelete='CASCADE'), nullable=False, index=True)
    effective_date          = db.Column(db.Date, nullable=False)
    change_types            = db.Column(db.JSON)  # list of strings, e.g. ["vehicle_add", "coverage_change"]
    before_state            = db.Column(db.JSON)  # full snapshot before change
    after_state             = db.Column(db.JSON)  # full snapshot after change
    change_summary          = db.Column(db.JSON)  # [{"section":"...", "field":"...", "before":"...", "after":"..."}]
    notes                   = db.Column(db.Text)
    requested_by            = db.Column(db.String(255))
    # financial fields — nullable, filled at change time or updated later
    premium_change          = db.Column(db.Numeric(10, 2), nullable=True)
    premium_type            = db.Column(db.String(20), nullable=True)  # endorsement|discount|surcharge|correction|renewal|new_business
    premium_notes           = db.Column(db.Text, nullable=True)
    change_document_id      = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True)
    # nullable stub for future integration
    linked_policy_event_id  = db.Column(db.Integer, db.ForeignKey('policy_transactions.id'), nullable=True)
    created_at              = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    policy = db.relationship('AutoPolicy', back_populates='change_logs')
