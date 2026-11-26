from datetime import date, datetime, timezone
from decimal import Decimal

from app.extensions import db
from sqlalchemy import CheckConstraint
from sqlalchemy.orm import validates, backref as sa_backref, declared_attr

# `db` is provided by `app.extensions` to ensure a single SQLAlchemy instance
# is shared across the application and models.


class VersionedMixin:
    """Adds an opaque `_version` counter for optimistic locking.

    ORM updates/deletes predicate on the loaded counter; changed rows advance
    it automatically. Counters are opaque, not a count of business commands.
    Bulk SQL writes bypass mapper versioning and need explicit command guards.

    Exposes it as a plain `version` property/setter so route and schema code
    never has to touch the underscored column name directly. Mix in via
    ``class Foo(VersionedMixin, db.Model):`` (mixin first so its column
    definition is picked up by the declarative metaclass).
    """
    _version = db.Column(db.Integer, default=1, nullable=False)

    @declared_attr
    def __mapper_args__(cls):
        return {"version_id_col": cls._version}

    @property
    def version(self):
        return self._version

    @version.setter
    def version(self, value):
        self._version = value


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
    # Which coverage form applies: 'auto', 'commercial', or NULL (none/generic)
    coverage_type = db.Column(db.String(20), nullable=True)  # 'auto' | 'home' | 'commercial' | None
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

class Budget(db.Model):
    """Budget with monthly tracking and rollover support."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(128), nullable=False)
    budget_type = db.Column(db.String(16), nullable=False, default='expense')  # 'income' | 'expense'
    budget_group = db.Column(db.String(64), nullable=True)  # e.g. 'Housing', 'Transport'
    tax_category_id = db.Column(db.Integer, db.ForeignKey("tax_category.id"), nullable=True, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    is_deductible = db.Column(db.Boolean, default=False)
    description = db.Column(db.String(256))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    # Relationships
    tax_category = db.relationship("TaxCategory", backref="budgets", foreign_keys=[tax_category_id])
    monthly_amounts = db.relationship("BudgetMonth", back_populates="budget", cascade="all, delete-orphan", order_by="BudgetMonth.month")

    def __repr__(self):
        return f"<Budget {self.category} {self.year}>"
    
    def to_dict(self, include_monthly=False):
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "category": self.category,
            "tax_category_id": self.tax_category_id,
            "tax_category_value": self.tax_category.value if self.tax_category else None,
            "tax_category_label": self.tax_category.label if self.tax_category else None,
            "year": self.year,
            "is_deductible": self.is_deductible,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_monthly:
            result["monthly"] = [m.to_dict() for m in self.monthly_amounts]
        return result


class BudgetMonth(db.Model):
    """Monthly budget amounts with rollover support."""
    __tablename__ = "budget_month"
    id = db.Column(db.Integer, primary_key=True)
    budget_id = db.Column(db.Integer, db.ForeignKey("budget.id", ondelete="CASCADE"), nullable=False, index=True)
    month = db.Column(db.Integer, nullable=False, index=True)  # 1-12
    amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    actual_amount = db.Column(db.Numeric(12, 2), nullable=True)  # what was actually spent/earned
    notes = db.Column(db.String(512))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (
        db.UniqueConstraint('budget_id', 'month', name='uq_budget_month_budget_month'),
    )
    
    # Relationships
    budget = db.relationship("Budget", back_populates="monthly_amounts")
    
    def __repr__(self):
        return f"<BudgetMonth {self.budget_id} M{self.month}: ${self.amount}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "budget_id": self.budget_id,
            "month": self.month,
            "amount": float(self.amount),
            "actual_amount": float(self.actual_amount) if self.actual_amount is not None else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Debt(db.Model):
    """Revolving debt tracking (credit cards, lines of credit) for payoff planning."""
    __tablename__ = "debt"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    debt_type = db.Column(db.String(32), nullable=False, default='credit_card')  # credit_card | loc | other
    balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    interest_rate = db.Column(db.Numeric(6, 4), nullable=False, default=0)  # annual rate e.g. 0.1999
    minimum_payment = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    credit_limit = db.Column(db.Numeric(12, 2), nullable=True)
    notes = db.Column(db.String(512), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<Debt {self.name} ${self.balance}>"


class VehicleExpense(db.Model):
    """Comprehensive vehicle expense tracking for T2125 Motor Vehicle Expenses."""
    __tablename__ = "vehicle_expense"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    
    # Vehicle identification
    vehicle_description = db.Column(db.String(256))  # Make, model, year (e.g., "2020 Honda Civic")
    
    # Purchase/sale information for CCA
    purchase_date = db.Column(db.Date, nullable=True)
    purchase_price = db.Column(db.Numeric(12, 2), default=0)  # Original cost
    sale_date = db.Column(db.Date, nullable=True)
    sale_price = db.Column(db.Numeric(12, 2), default=0)
    
    # Odometer and usage
    odometer_start = db.Column(db.Integer, default=0)  # Start of year
    odometer_end = db.Column(db.Integer, default=0)    # End of year
    business_km = db.Column(db.Integer, default=0)
    personal_km = db.Column(db.Integer, default=0)
    
    # CCA (Capital Cost Allowance) tracking
    cca_class = db.Column(db.String(16), default='10')  # Usually Class 10 (30%) or 10.1 for passenger vehicles
    cca_rate = db.Column(db.Numeric(5, 4), default=0.30)  # 30% for Class 10
    ucc_beginning = db.Column(db.Numeric(12, 2), default=0)  # Undepreciated Capital Cost at start of year
    cca_claimed = db.Column(db.Numeric(12, 2), default=0)   # CCA claimed this year
    ucc_ending = db.Column(db.Numeric(12, 2), default=0)    # UCC at end of year
    
    # Operating expenses (annual totals)
    fuel = db.Column(db.Numeric(12, 2), default=0)
    insurance = db.Column(db.Numeric(12, 2), default=0)
    license_registration = db.Column(db.Numeric(12, 2), default=0)
    maintenance_repairs = db.Column(db.Numeric(12, 2), default=0)
    lease_payments = db.Column(db.Numeric(12, 2), default=0)  # If leasing
    loan_interest = db.Column(db.Numeric(12, 2), default=0)   # Interest portion only
    
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'year', 'vehicle_description', name='uq_vehicle_user_year_desc'),)
    
    def __repr__(self):
        return f"<VehicleExpense {self.vehicle_description} {self.year}>"
    
    @property
    def total_km(self):
        """Calculate total kilometers driven."""
        return self.business_km + self.personal_km
    
    @property
    def business_percent(self):
        """Calculate business use percentage."""
        if self.total_km == 0:
            return 0
        return (self.business_km / self.total_km) * 100
    
    @property
    def total_expenses(self):
        """Calculate total vehicle expenses before business percentage."""
        return (self.fuel + self.insurance + self.license_registration + 
                self.maintenance_repairs + self.lease_payments + self.loan_interest)
    
    @property
    def deductible_expenses(self):
        """Calculate deductible expenses (operating expenses * business %)."""
        return self.total_expenses * (self.business_percent / 100)
    
    @property
    def deductible_cca(self):
        """Calculate deductible CCA (CCA * business %)."""
        return self.cca_claimed * (self.business_percent / 100)
    
    @property
    def total_deduction(self):
        """Total vehicle deduction for T2125."""
        return self.deductible_expenses + self.deductible_cca
    
    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "vehicle_description": self.vehicle_description,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "purchase_price": float(self.purchase_price),
            "sale_date": self.sale_date.isoformat() if self.sale_date else None,
            "sale_price": float(self.sale_price),
            "odometer_start": self.odometer_start,
            "odometer_end": self.odometer_end,
            "business_km": self.business_km,
            "personal_km": self.personal_km,
            "total_km": self.total_km,
            "business_percent": round(self.business_percent, 2),
            "cca_class": self.cca_class,
            "cca_rate": float(self.cca_rate),
            "ucc_beginning": float(self.ucc_beginning),
            "cca_claimed": float(self.cca_claimed),
            "ucc_ending": float(self.ucc_ending),
            "fuel": float(self.fuel),
            "insurance": float(self.insurance),
            "license_registration": float(self.license_registration),
            "maintenance_repairs": float(self.maintenance_repairs),
            "lease_payments": float(self.lease_payments),
            "loan_interest": float(self.loan_interest),
            "total_expenses": float(self.total_expenses),
            "deductible_expenses": float(self.deductible_expenses),
            "deductible_cca": float(self.deductible_cca),
            "total_deduction": float(self.total_deduction),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class HomeOfficeExpense(db.Model):
    """Comprehensive home office expense tracking for T2125 Business Use of Home."""
    __tablename__ = "home_office_expense"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    
    # Space calculation
    home_type = db.Column(db.String(32), default='rent')  # 'rent' or 'own'
    total_square_feet = db.Column(db.Numeric(10, 2), default=0)
    office_square_feet = db.Column(db.Numeric(10, 2), default=0)
    
    # Annual expenses
    rent = db.Column(db.Numeric(12, 2), default=0)  # If renting
    mortgage_interest = db.Column(db.Numeric(12, 2), default=0)  # Interest only, not principal
    property_tax = db.Column(db.Numeric(12, 2), default=0)
    home_insurance = db.Column(db.Numeric(12, 2), default=0)
    electricity = db.Column(db.Numeric(12, 2), default=0)
    heat = db.Column(db.Numeric(12, 2), default=0)
    water = db.Column(db.Numeric(12, 2), default=0)
    maintenance = db.Column(db.Numeric(12, 2), default=0)  # Cleaning, minor repairs
    other_expenses = db.Column(db.Numeric(12, 2), default=0)
    
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'year', name='uq_home_office_user_year'),)
    
    def __repr__(self):
        return f"<HomeOfficeExpense {self.year} {self.business_percent}%>"
    
    @property
    def business_percent(self):
        """Calculate business use percentage based on square footage."""
        if self.total_square_feet == 0:
            return 0
        return (self.office_square_feet / self.total_square_feet) * 100
    
    @property
    def total_expenses(self):
        """Calculate total home expenses before business percentage."""
        return (self.rent + self.mortgage_interest + self.property_tax + 
                self.home_insurance + self.electricity + self.heat + 
                self.water + self.maintenance + self.other_expenses)
    
    @property
    def deductible_amount(self):
        """Calculate deductible home office expenses (total * business %)."""
        return self.total_expenses * (self.business_percent / 100)
    
    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "home_type": self.home_type,
            "total_square_feet": float(self.total_square_feet),
            "office_square_feet": float(self.office_square_feet),
            "business_percent": round(self.business_percent, 2),
            "rent": float(self.rent),
            "mortgage_interest": float(self.mortgage_interest),
            "property_tax": float(self.property_tax),
            "home_insurance": float(self.home_insurance),
            "electricity": float(self.electricity),
            "heat": float(self.heat),
            "water": float(self.water),
            "maintenance": float(self.maintenance),
            "other_expenses": float(self.other_expenses),
            "total_expenses": float(self.total_expenses),
            "deductible_amount": float(self.deductible_amount),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class HomeOfficeSettings(db.Model):
    __tablename__ = "home_office_settings"
    id = db.Column(db.Integer, primary_key=True)
    # Link settings to a specific user (one-to-one)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=False, index=True)
    total_rooms = db.Column(db.Numeric(5, 2), nullable=False)
    office_rooms = db.Column(db.Numeric(5, 2), nullable=False)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<HomeOfficeSettings {self.office_rooms}/{self.total_rooms} rooms>"

    def to_dict(self):
        return {
            "id": self.id,
            "total_rooms": float(self.total_rooms) if self.total_rooms is not None else None,
            "office_rooms": float(self.office_rooms) if self.office_rooms is not None else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "user_id": self.user_id,
        }


class PersonalInfo(db.Model):
    __tablename__ = "personal_info"
    id = db.Column(db.Integer, primary_key=True)
    # Associate personal info with a specific user (one-to-one)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, unique=False, index=True)
    first_name = db.Column(db.String(128))
    middle_name = db.Column(db.String(128))
    last_name = db.Column(db.String(128))
    business_name = db.Column(db.String(256))

    @property
    def full_name(self):
        """Computed full name from first + middle + last."""
        parts = [p for p in [self.first_name, self.middle_name, self.last_name] if p]
        return ' '.join(parts) if parts else ''
    email = db.Column(db.String(256))
    phone = db.Column(db.String(64))
    address = db.Column(db.String(512))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(16))
    country = db.Column(db.String(64), default="Canada")
    timezone = db.Column(db.String(128))
    # Tax fields: spouse and dependents
    has_spouse = db.Column(db.Boolean, default=False)
    num_dependent_children = db.Column(db.Integer, default=0)
    # Tax installments paid (scoped by year)
    tax_installments_2024 = db.Column(db.Numeric(10, 2), default=0)
    tax_installments_2025 = db.Column(db.Numeric(10, 2), default=0)
    tax_installments_2026 = db.Column(db.Numeric(10, 2), default=0)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def __repr__(self):
        return f"<PersonalInfo {self.full_name or self.business_name or self.id}>"


class ClientActivity(db.Model):
    """
    Comprehensive activity log for client interactions.
    Tracks both system-generated events (policy changes, documents) and manual activities.
    """
    __tablename__ = "client_activities"
    
    # Primary key
    id = db.Column(db.Integer, primary_key=True)
    
    # Activity classification
    activity_type = db.Column(db.String(32), nullable=False, index=True)
    # Types: manual, policy_change, policy_renewal, policy_cancellation, 
    #        document_generated, document_uploaded, email_sent, certificate_issued
    
    source = db.Column(db.String(16), default='manual', nullable=False)
    # Sources: manual (user-created), system (auto-generated)
    
    # Core content
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text)
    notes = db.Column(db.Text, nullable=True)  # Closing/resolution note
    
    # Status tracking
    status = db.Column(db.String(16), default='open', nullable=False, index=True)
    # Status: open, closed
    
    priority = db.Column(db.String(16), default='medium', nullable=False, index=True)
    # Priority: low, medium, high, urgent
    
    # Relationships (client_customer_code is optional for standalone/general tasks)
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("account.customer_code"), 
        nullable=True, 
        index=True
    )
    google_event_id = db.Column(db.String(255), nullable=True)
    
    related_policy_id = db.Column(
        db.Integer, 
        db.ForeignKey("policy_term.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    
    related_document_id = db.Column(
        db.Integer,
        db.ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # User tracking
    created_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    
    assigned_to_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    # NOTE: assigned_to_user_id is for future use - not implemented in UI yet
    
    # Status change tracking
    closed_at = db.Column(db.DateTime, nullable=True)
    closed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    
    # Follow-up and reminders
    follow_up_date = db.Column(db.Date, nullable=True)
    reminder_sent = db.Column(db.Boolean, default=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships (backrefs)
    client = db.relationship('Account', backref='activities', foreign_keys=[client_customer_code])
    policy = db.relationship('PolicyTerm', backref='activities', foreign_keys=[related_policy_id])
    document = db.relationship('Document', backref='activities', foreign_keys=[related_document_id])
    created_by = db.relationship('User', foreign_keys=[created_by_user_id], backref='created_activities')
    assigned_to = db.relationship('User', foreign_keys=[assigned_to_user_id], backref='assigned_activities')
    closed_by = db.relationship('User', foreign_keys=[closed_by_user_id], backref='closed_activities')
    
    def __repr__(self):
        return f"<ClientActivity {self.id}: {self.activity_type} - {self.title[:30]}>"


class Referral(db.Model):
    """Track referrals from existing clients."""
    __tablename__ = "referral"
    id = db.Column(db.Integer, primary_key=True)
    referrer_customer_code = db.Column(db.String(10), db.ForeignKey("account.customer_code"), nullable=True, index=True)
    prospect_name = db.Column(db.String(256), nullable=False)
    prospect_phone = db.Column(db.String(32), nullable=True)
    prospect_email = db.Column(db.String(256), nullable=True)
    status = db.Column(db.String(32), nullable=False, default='new', index=True)  # new, contacted, scheduled, quoted, converted, lost
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.Date, default=date.today, nullable=False)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today, nullable=False)
    converted_customer_code = db.Column(db.String(10), db.ForeignKey("account.customer_code"), nullable=True)
    
    # Relationships
    referrer = db.relationship("Account", foreign_keys=[referrer_customer_code], backref="referrals_given")
    converted_client = db.relationship("Account", foreign_keys=[converted_customer_code], backref="referral_source")
    
    def __repr__(self):
        return f"<Referral {self.prospect_name} from {self.referrer_customer_code}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "referrer_customer_code": self.referrer_customer_code,
            "referrer_name": self.referrer.name if self.referrer else None,
            "prospect_name": self.prospect_name,
            "prospect_phone": self.prospect_phone,
            "prospect_email": self.prospect_email,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "converted_customer_code": self.converted_customer_code,
        }


class EmailTemplate(db.Model):
    """Email templates for marketing and communication."""
    __tablename__ = "email_template"
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False, index=True)  # e.g., 'renewal', 'crossSellAuto'
    name = db.Column(db.String(128), nullable=False)  # Display name
    subject = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_system = db.Column(db.Boolean, default=False, nullable=False)  # System templates can't be deleted
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<EmailTemplate {self.key}: {self.name}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "key": self.key,
            "name": self.name,
            "subject": self.subject,
            "body": self.body,
            "is_system": self.is_system,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Account(VersionedMixin, db.Model):
    __tablename__ = 'account'
    # Make customer_code the single primary key (exactly 6 digits)
    customer_code = db.Column(db.String(6), primary_key=True, nullable=False)
    customer_type = db.Column(db.String(16))  # 'personal' or 'commercial'
    name = db.Column(db.String(128), nullable=False)  # computed from AccountMember records
    contact = db.Column(db.String(128))
    phones = db.Column(db.JSON, default=list)  # e.g. [{"type":"mobile","number":"555-1234"}, ...]
    emails = db.Column(db.JSON, default=list)  # e.g. [{"type":"personal","email":"addr@co"}, ...]
    # Expanded address fields (address1 is now the sole authoritative street-address field —
    # the legacy single-string `address` column was dropped, see migration 20261016_006)
    address1 = db.Column(db.String(256))
    address2 = db.Column(db.String(256))
    city = db.Column(db.String(128))
    province = db.Column(db.String(64))
    postal_code = db.Column(db.String(32))
    notes = db.Column(db.Text, nullable=True)
    active = db.Column(db.Boolean, default=True)
    policy_rewrite_enabled = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    is_test_data = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Prospect / lifecycle fields (used to represent prospects without a separate table)
    is_prospect = db.Column(db.Boolean, nullable=False, default=False, index=True)
    lifecycle_status = db.Column(db.String(32), nullable=True, default='client')
    source = db.Column(db.String(64), nullable=True)
    prospect_stage = db.Column(db.String(64), nullable=True)
    converted_from_prospect_id = db.Column(db.Integer, nullable=True)
    do_not_solicit = db.Column(db.Boolean, nullable=False, default=False)
    follow_up_date = db.Column(db.Date, nullable=True)
    estimated_annual_premium = db.Column(db.Numeric(12, 2), nullable=True)
    # Timestamps
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    # Broker ownership — who manages this client
    brokerage_id    = db.Column(db.Integer, db.ForeignKey('brokerages.id',  ondelete='SET NULL'), nullable=True, index=True)
    branch_id       = db.Column(db.Integer, db.ForeignKey('branches.id',    ondelete='SET NULL'), nullable=True, index=True)
    writing_user_id = db.Column(db.Integer, db.ForeignKey('users.id',       ondelete='SET NULL'), nullable=True, index=True)

    brokerage_rel    = db.relationship('Brokerage', foreign_keys=[brokerage_id])
    branch_rel       = db.relationship('Branch',    foreign_keys=[branch_id])
    writing_user_rel = db.relationship('User',      foreign_keys=[writing_user_id])

    # Relationships
    # One row per policy TERM (NBS/RWL) — was named `policies` prior to the
    # Policy/PolicyTerm rename; kept as `policy_terms` to disambiguate from
    # the identity-level `policies` relationship below.
    policy_terms = db.relationship("PolicyTerm", backref="account_rel", foreign_keys="PolicyTerm.client_customer_code")
    # One row per renewal chain (identity-level).
    policies = db.relationship("Policy", backref="account", foreign_keys="Policy.client_customer_code")

    __table_args__ = (
        CheckConstraint("length(customer_code) = 6 AND customer_code >= '000000' AND customer_code <= '999999'", name="chk_customer_code_digits"),
        CheckConstraint(
            "phones IS NULL OR json_typeof(phones) = 'array'",
            name="ck_account_phones_array",
        ),
        CheckConstraint(
            "emails IS NULL OR json_typeof(emails) = 'array'",
            name="ck_account_emails_array",
        ),
    )

    # Legacy alias property
    @property
    def terms(self):
        return self.policy_terms

    # Helper properties for easy access to the preferred (primary) contact entry
    @property
    def primary_phone(self):
        """Get the primary phone number from phones JSON array"""
        if self.phones and isinstance(self.phones, list) and len(self.phones) > 0:
            # Find primary type first, otherwise return first phone
            primary = next((p.get('number') for p in self.phones if p.get('type') == 'primary'), None)
            if primary:
                return primary
            # Fallback to first phone
            return self.phones[0].get('number')
        return None
    
    @property
    def primary_email(self):
        """Get the primary email from emails JSON array"""
        if self.emails and isinstance(self.emails, list) and len(self.emails) > 0:
            # Find primary type first, otherwise return first email
            primary = next((e.get('email') for e in self.emails if e.get('type') == 'primary'), None)
            if primary:
                return primary
            # Fallback to first email
            return self.emails[0].get('email')
        return None

    @staticmethod
    def generate_customer_code():
        """Generate a unique 6-digit customer code"""
        import random

        while True:
            code = str(random.randint(100000, 999999))
            if not Account.query.filter_by(customer_code=code).first():
                return code

    @validates('customer_code')
    def validate_customer_code(self, key, value):
        if value is None:
            raise ValueError('customer_code cannot be null')
        if not isinstance(value, str) or not value.isdigit() or len(value) != 6:
            raise ValueError('customer_code must be exactly 6 digits (0-9)')
        return value

    def __repr__(self):
        return f"<Account {self.name} ({self.customer_code})>"

    # Member/account associations now go exclusively through AccountMemberLink
    # (customer_code -> member_id), since a Member can be linked to multiple
    # accounts. The old 1:1 `account_members` relationship (via the dropped
    # AccountMember.customer_code column) has been removed.


# Backward-compat alias — remove once all code uses Account directly
Client = Account





class MemberRelationshipType(db.Model):
    """Admin-managed lookup: defines the allowed relationship/role values for AccountMember."""
    __tablename__ = 'member_relationship_types'

    id          = db.Column(db.Integer, primary_key=True)
    code        = db.Column(db.String(64),  nullable=False, unique=True)   # e.g. 'spouse'
    label       = db.Column(db.String(128), nullable=False)                # e.g. 'Spouse'
    # Which member_type this relationship applies to
    member_type = db.Column(db.String(16),  nullable=False)                # 'insured' | 'contact' | 'both'
    is_active   = db.Column(db.Boolean,     nullable=False, default=True)
    sort_order  = db.Column(db.Integer,     nullable=False, default=0)

    def __repr__(self):
        return f"<MemberRelationshipType {self.code}>"


class AccountMember(VersionedMixin, db.Model):
    """
    A person (or entity) associated with a client account via AccountMemberLink.
    member_type ('insured' | 'contact' | 'entity') is scoped PER LINK — the
    same person can have a different role on different accounts — see
    AccountMemberLink.member_type and the primary_member_type property below.
    """
    __tablename__ = 'account_members'
    __table_args__ = (
        CheckConstraint(
            "phones IS NULL OR json_typeof(phones) = 'array'",
            name="ck_account_members_phones_array",
        ),
        CheckConstraint(
            "emails IS NULL OR json_typeof(emails) = 'array'",
            name="ck_account_members_emails_array",
        ),
        CheckConstraint(
            "addresses IS NULL OR json_typeof(addresses) = 'array'",
            name="ck_account_members_addresses_array",
        ),
    )

    id            = db.Column(db.Integer, primary_key=True)
    relationship  = db.Column(db.String(64),  nullable=True)     # FK code from member_relationship_types
    company_name  = db.Column(db.String(128), nullable=True)     # entity members only
    first_name    = db.Column(db.String(64),  nullable=True)     # null for entity members
    last_name     = db.Column(db.String(64),  nullable=True)
    dob           = db.Column(db.Date,         nullable=True)    # date of birth (useful for auto underwriting)
    phones        = db.Column(db.JSON,         default=list)     # [{"type":"mobile","number":"..."}]
    emails        = db.Column(db.JSON,         default=list)     # [{"type":"personal","email":"..."}]
    addresses     = db.Column(db.JSON,         default=list)     # [{"type":"mailing","is_primary":true,"address1":"","address2":null,"city":"","province":"","postal_code":""}]
    is_primary    = db.Column(db.Boolean,      default=False, nullable=False)
    notes         = db.Column(db.Text,         nullable=True)
    # Optional link to a synced Google contact
    google_contact_id = db.Column(
        db.Integer,
        db.ForeignKey('google_contact.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at    = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    google_contact_rel = db.relationship('GoogleContact', foreign_keys=[google_contact_id])
    policy_insureds    = db.relationship('PolicyInsured', back_populates='member', cascade='all, delete-orphan')
    account_links      = db.relationship('AccountMemberLink', back_populates='member', cascade='all, delete-orphan')
    # No cascade/delete-orphan — AutoDriver.member_id is ondelete='RESTRICT',
    # a member can never be hard-deleted while any driver row (active or
    # historical) still points at them. See delete_member_global().
    policy_drivers     = db.relationship('AutoDriver', back_populates='member')

    @property
    def primary_member_type(self):
        """Best overall type across this member's active account links
        (entity > insured > contact priority, matching the frontend's
        member-type grouping order), since member_type is scoped per-link —
        the same person can be 'insured' on their own account and 'contact'
        on another. Defaults to 'contact' when there's no active link (e.g.
        a driver-only member)."""
        active_types = {l.member_type for l in self.account_links if l.end_date is None}
        for t in ('entity', 'insured', 'contact'):
            if t in active_types:
                return t
        return 'contact'

    def __repr__(self):
        label = self.company_name or f"{self.first_name or ''} {self.last_name or ''}".strip()
        return f"<AccountMember {label} ({self.id})>"


class AccountMemberLink(db.Model):
    """
    Join table linking a global Member (AccountMember) to an Account (Client).
    A Member is a global entity — the same person can be linked to multiple
    accounts (e.g. a son who is a driver on his parents' policy but also has
    his own account), and can independently be an AutoDriver/PolicyInsured on
    any policy regardless of which account(s) they're linked to.

    An active link (end_date IS NULL) IS what makes a member show up in an
    account's "Contacts" list — there is no separate is_contact flag. Removing
    a member from an account's contacts soft-deletes this row (sets end_date)
    rather than touching the member or any of their policy driver/insured
    roles, so history is preserved and the member can be re-linked later
    (e.g. re-adding a son who moved back in, or an employee who returns).

    member_type ('insured' | 'contact' | 'entity') is scoped PER LINK, not on
    the global Member — the same person can be 'insured' (a named account
    holder) on their own account while being a 'contact' (dependent) on a
    different account (e.g. a son is insured on his own auto policy/account,
    but a mere contact/dependent on his parents' account). This drives
    Client._auto_name() and the Contacts list "Insured"/"Dependent" tagging.

    This is distinct from PolicyInsured, which is the per-POLICY named-insured
    designation (can differ from the account-level role — e.g. someone could
    be an account 'insured' but not listed as a named insured on every one of
    the account's policies).
    """
    __tablename__ = 'account_member_links'

    id            = db.Column(db.Integer, primary_key=True)
    customer_code = db.Column(
        db.String(6),
        db.ForeignKey('account.customer_code', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    member_id     = db.Column(
        db.Integer,
        db.ForeignKey('account_members.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    member_type   = db.Column(db.String(16),  nullable=False, default='contact', server_default='contact')  # 'insured' | 'contact' | 'entity'
    relationship  = db.Column(db.String(64),  nullable=True)  # FK code from member_relationship_types
    is_primary    = db.Column(db.Boolean,     default=False, nullable=False)
    end_date      = db.Column(db.Date,        nullable=True)  # NULL = active link
    created_at    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at    = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.Index(
            'ux_account_member_links_active',
            'customer_code', 'member_id',
            unique=True,
            postgresql_where=(end_date.is_(None)),
        ),
    )

    client = db.relationship('Account', foreign_keys=[customer_code])
    member = db.relationship('AccountMember', back_populates='account_links')

    def __repr__(self):
        status = 'active' if self.end_date is None else f'ended {self.end_date}'
        return f"<AccountMemberLink {self.customer_code}/member={self.member_id} ({status})>"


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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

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
        from sqlalchemy import exists
        return db.session.query(
            exists().where(CommercialPolicyCoverage.policy_id == self.id)
        ).scalar() or False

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


# NOTE: PolicyEvent was removed in the Phase C rewrite (POLICY_LIFECYCLE_REWRITE_PLAN.md).
# PolicyTransaction (defined further below) is now the sole canonical financial
# transaction record — see that class for the full replacement.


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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    insurance_company = db.relationship("InsuranceCompany", backref=db.backref("short_rate_tables", lazy="dynamic"))
    line_of_business = db.relationship("LineOfBusiness", backref=db.backref("short_rate_tables", lazy="dynamic"))

    def __repr__(self):
        return f"<ShortRateCancellationTable {self.name} ({self.table_type})>"


class EarningsAdjustment(db.Model):
    """
    One-time manual adjustment to a single earnings payment month.

    Used to reconcile drift where accounting processes old/orphaned transactions
    that are no longer in the system, so the earnings totals match the insurer
    statements.  The adjustment is applied as a signed dollar amount on top of
    the calculated commission totals for the given payment_month.
    """
    __tablename__ = "earnings_adjustment"

    id          = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # Payment month the adjustment belongs to (YYYY-MM), e.g. "2025-03"
    payment_month = db.Column(db.String(7), nullable=False, index=True)
    # Signed adjustment amount in dollars (positive = add, negative = deduct)
    amount      = db.Column(db.Numeric(14, 2), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    created_by  = db.Column(db.String(200), nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<EarningsAdjustment {self.payment_month} {self.amount}>"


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




# Authentication models

# Association table for Users <-> Roles
roles_users = db.Table(
    'roles_users',
    db.Column('user_id', db.Integer(), db.ForeignKey('users.id'), primary_key=True),
    db.Column('role_id', db.Integer(), db.ForeignKey('roles.id'), primary_key=True),
)


class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))

    def __repr__(self):
        return f"<Role {self.name}>"


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(256), unique=True, nullable=False, index=True)
    username = db.Column(db.String(128), unique=True, nullable=True)
    # `password` stores the hashed password (Flask-Security expects this name)
    password = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    fs_uniquifier = db.Column(db.String(255), unique=True, nullable=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.Date, default=date.today)
    
    # Organizational structure (added by migration modify_existing_001)
    brokerage_id = db.Column(db.Integer, db.ForeignKey('brokerages.id'), nullable=True, index=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=True, index=True)
    user_level = db.Column(db.String(20), nullable=True)  # agent, branch_manager, regional_manager, corporate
    department = db.Column(db.String(100), nullable=True)
    
    # Employment information
    employment_type = db.Column(db.String(20), nullable=True)  # full_time, part_time, contractor, commission_only
    hire_date = db.Column(db.Date, nullable=True)
    termination_date = db.Column(db.Date, nullable=True)
    employee_number = db.Column(db.String(50), nullable=True)
    reports_to_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Licensing
    license_number = db.Column(db.String(50), nullable=True)
    license_expiry = db.Column(db.Date, nullable=True)
    license_province = db.Column(db.String(2), nullable=True)
    
    # Compensation
    base_salary = db.Column(db.Numeric(12, 2), nullable=True)
    default_commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'), nullable=True)
    
    # Permissions
    can_manage_branches = db.Column(db.Boolean, nullable=False, default=False)
    can_view_all_clients = db.Column(db.Boolean, nullable=False, default=False)
    accessible_branch_ids = db.Column(db.JSON, nullable=True)
    
    # Performance targets
    monthly_target_policies = db.Column(db.Integer, nullable=True)
    monthly_target_revenue = db.Column(db.Numeric(12, 2), nullable=True)

    # Google Calendar integration
    google_calendar_access_token  = db.Column(db.Text, nullable=True)
    google_calendar_refresh_token = db.Column(db.Text, nullable=True)
    google_calendar_token_expiry  = db.Column(db.DateTime, nullable=True)
    google_calendar_email         = db.Column(db.String(256), nullable=True)

    # Google Sign-In — explicit-link only, set via Account Settings while already
    # logged in. Separate from the Calendar/Contacts tokens above (different scopes,
    # different trust model — see app/services/google/oauth_service.py).
    google_sub         = db.Column(db.String(255), unique=True, nullable=True, index=True)
    google_login_email = db.Column(db.String(256), nullable=True)  # display only — lookup is by google_sub

    # GitHub Copilot account connection. Credentials are Fernet-encrypted at rest.
    github_copilot_access_token = db.Column(db.Text, nullable=True)
    github_copilot_refresh_token = db.Column(db.Text, nullable=True)
    github_copilot_access_token_expires_at = db.Column(db.DateTime, nullable=True)
    github_copilot_refresh_token_expires_at = db.Column(db.DateTime, nullable=True)
    github_copilot_user_id = db.Column(db.BigInteger, nullable=True, unique=True, index=True)
    github_copilot_username = db.Column(db.String(39), nullable=True)
    github_copilot_connected_at = db.Column(db.DateTime, nullable=True)

    # One-to-one relationship to PersonalInfo and HomeOfficeSettings
    personal_info = db.relationship(
        "PersonalInfo", uselist=False, backref="user", foreign_keys="PersonalInfo.user_id"
    )
    home_office_settings = db.relationship(
        "HomeOfficeSettings",
        uselist=False,
        backref="user",
        foreign_keys="HomeOfficeSettings.user_id",
    )
    # One-to-many: budgets owned by this user
    budgets = db.relationship("Budget", backref="user", foreign_keys="Budget.user_id")

    # Roles relationship used by Flask-Security
    roles = db.relationship('Role', secondary=roles_users, backref=db.backref('users', lazy='dynamic'))

    # Backwards-compatibility property for code referencing `password_hash`
    @property
    def password_hash(self):
        return self.password

    @password_hash.setter
    def password_hash(self, value):
        self.password = value


class SocialContentAsset(db.Model):
    __tablename__ = "social_content_assets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    storage_key = db.Column(db.String(64), nullable=False, unique=True)
    mime_type = db.Column(db.String(32), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    width = db.Column(db.Integer, nullable=False)
    height = db.Column(db.Integer, nullable=False)
    alt_text = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])


class SocialBrandProfile(db.Model):
    __tablename__ = "social_brand_profiles"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    settings = db.Column(db.JSON, nullable=False, default=dict)
    logo_asset_id = db.Column(db.Integer, db.ForeignKey("social_content_assets.id", ondelete="SET NULL"), nullable=True)


class SocialPostDraft(db.Model):
    __tablename__ = "social_post_drafts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("social_content_assets.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(180), nullable=False)
    caption = db.Column(db.Text, nullable=False, default="")
    platforms = db.Column(db.JSON, nullable=False, default=list)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    published_at = db.Column(db.DateTime, nullable=True)
    published_url = db.Column(db.String(2048), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])
    asset = db.relationship("SocialContentAsset", foreign_keys=[asset_id])


class ClientDocument(db.Model):
    __tablename__ = "client_document"

    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6), db.ForeignKey("account.customer_code"), nullable=False, index=True
    )
    policy_id = db.Column(db.Integer, db.ForeignKey("policy_term.id"), nullable=True, index=True)
    filename = db.Column(db.String(512), nullable=False)  # Stored filename on disk
    original_filename = db.Column(db.String(512), nullable=True)  # Original filename when uploaded
    certificate_holder_name = db.Column(db.String(256), nullable=True)
    certificate_holder_id = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.utcnow())
    updated_at = db.Column(db.DateTime, default=lambda: datetime.utcnow(), onupdate=lambda: datetime.utcnow())

    # Relationships
    client = db.relationship("Account", foreign_keys=[client_customer_code],
                            primaryjoin="ClientDocument.client_customer_code == Account.customer_code")
    policy = db.relationship("PolicyTerm", foreign_keys=[policy_id])

    # Legacy alias
    @property
    def term_id(self):
        return self.policy_id

    @term_id.setter
    def term_id(self, value):
        self.policy_id = value

    @property
    def term(self):
        return self.policy

    def __repr__(self):
        return f"<ClientDocument {self.id} {self.filename}>"


class TaxCategory(db.Model):
    """Tax deductible expense categories for CRA T2125 and business use forms."""
    __tablename__ = "tax_category"
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.String(64), unique=True, nullable=False, index=True)  # 'advertising', 'meals', etc.
    label = db.Column(db.String(256), nullable=False)  # 'T2125 - Advertising'
    category_group = db.Column(db.String(64))  # 'T2125', 'vehicle', 'home'
    is_active = db.Column(db.Boolean, default=True, index=True)
    display_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    def to_dict(self):
        return {
            "id": self.id,
            "value": self.value,
            "label": self.label,
            "category_group": self.category_group,
            "is_active": self.is_active,
            "display_order": self.display_order,
        }

    def __repr__(self):
        return f"<TaxCategory {self.value}: {self.label}>"


class TaxBracket(db.Model):
    __tablename__ = "tax_bracket"
    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    jurisdiction = db.Column(db.String(32), nullable=False)  # "FEDERAL", "ON", "BC", "AB", etc.
    bracket_min = db.Column(db.Numeric(12, 2), nullable=False)
    bracket_max = db.Column(db.Numeric(12, 2), nullable=True)  # NULL = top bracket
    rate = db.Column(db.Numeric(5, 4), nullable=False)  # e.g., 0.15 for 15%
    basic_personal_amount = db.Column(db.Numeric(12, 2), nullable=True)  # BPA for credit calculation
    lowest_rate = db.Column(db.Numeric(5, 4), nullable=True)  # For CPP credit calculation
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    __table_args__ = (db.UniqueConstraint('year', 'jurisdiction', 'bracket_min', name='uq_tax_bracket'),)

    def __repr__(self):
        return f"<TaxBracket {self.year} {self.jurisdiction} ${self.bracket_min}+ @{self.rate}>"


class TaxProfile(db.Model):
    """Tax profile settings per user per year for tax estimation."""
    __tablename__ = "tax_profile"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    marital_status = db.Column(db.String(32))  # 'single', 'married'
    spouse_income = db.Column(db.Numeric(12, 2))
    number_of_children = db.Column(db.Integer, default=0)
    children_under_7 = db.Column(db.Integer, default=0)
    
    # Business percentages
    vehicle_business_percent = db.Column(db.Numeric(5, 2))
    home_office_business_percent = db.Column(db.Numeric(5, 2))
    
    # T2125 Operating Expenses (manually entered)
    advertising = db.Column(db.Numeric(12, 2), default=0)
    insurance = db.Column(db.Numeric(12, 2), default=0)
    interest_bank_charges = db.Column(db.Numeric(12, 2), default=0)
    professional_fees = db.Column(db.Numeric(12, 2), default=0)
    office_expenses = db.Column(db.Numeric(12, 2), default=0)
    supplies = db.Column(db.Numeric(12, 2), default=0)
    meals_entertainment = db.Column(db.Numeric(12, 2), default=0)
    rent = db.Column(db.Numeric(12, 2), default=0)
    salaries_wages = db.Column(db.Numeric(12, 2), default=0)
    telephone_utilities = db.Column(db.Numeric(12, 2), default=0)
    travel = db.Column(db.Numeric(12, 2), default=0)
    other_expenses = db.Column(db.Numeric(12, 2), default=0)
    cca = db.Column(db.Numeric(12, 2), default=0)
    
    # Manual vehicle expenses (not from budget)
    vehicle_fuel = db.Column(db.Numeric(12, 2), default=0)
    vehicle_license = db.Column(db.Numeric(12, 2), default=0)
    vehicle_maintenance = db.Column(db.Numeric(12, 2), default=0)
    
    # Tax deductions and credits
    rrsp_contributions = db.Column(db.Numeric(12, 2))
    childcare_expenses = db.Column(db.Numeric(12, 2))
    medical_expenses = db.Column(db.Numeric(12, 2))
    tuition_fees = db.Column(db.Numeric(12, 2))
    other_income = db.Column(db.Numeric(12, 2))
    tax_installments_paid = db.Column(db.Numeric(12, 2))
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)

    __table_args__ = (db.UniqueConstraint('user_id', 'year', name='uq_tax_profile_user_year'),)
    
    # Relationships to detailed expense tracking
    vehicle_expenses = db.relationship(
        "VehicleExpense",
        primaryjoin="and_(TaxProfile.user_id==VehicleExpense.user_id, TaxProfile.year==VehicleExpense.year)",
        foreign_keys="[VehicleExpense.user_id, VehicleExpense.year]",
        viewonly=True,
        overlaps="vehicle_expenses"
    )
    
    home_office_expense = db.relationship(
        "HomeOfficeExpense",
        primaryjoin="and_(TaxProfile.user_id==HomeOfficeExpense.user_id, TaxProfile.year==HomeOfficeExpense.year)",
        foreign_keys="[HomeOfficeExpense.user_id, HomeOfficeExpense.year]",
        uselist=False,  # One per year
        viewonly=True,
        overlaps="home_office_expense"
    )

    def __repr__(self):
        return f"<TaxProfile User:{self.user_id} Year:{self.year}>"
    
    def to_dict(self, include_expenses=False):
        """Convert to dictionary with optional detailed expenses."""
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "year": self.year,
            "marital_status": self.marital_status,
            "spouse_income": float(self.spouse_income) if self.spouse_income else None,
            "number_of_children": self.number_of_children,
            "children_under_7": self.children_under_7,
            "rrsp_contributions": float(self.rrsp_contributions) if self.rrsp_contributions else None,
            "childcare_expenses": float(self.childcare_expenses) if self.childcare_expenses else None,
            "medical_expenses": float(self.medical_expenses) if self.medical_expenses else None,
            "tuition_fees": float(self.tuition_fees) if self.tuition_fees else None,
            "other_income": float(self.other_income) if self.other_income else None,
            "tax_installments_paid": float(self.tax_installments_paid) if self.tax_installments_paid else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_expenses:
            result["vehicles"] = [v.to_dict() for v in self.vehicle_expenses] if self.vehicle_expenses else []
            result["home_office"] = self.home_office_expense.to_dict() if self.home_office_expense else None
        
        return result


class TokenBlacklist(db.Model):
    """Server-side JWT blacklist.  One row per revoked token (identified by jti claim).

    On logout the token's jti is inserted here.  verify_token() rejects any
    token whose jti is present in this table even if the signature is valid.
    Rows are safe to delete once expires_at has passed.
    """
    __tablename__ = "token_blacklist"
    id = db.Column(db.Integer, primary_key=True)
    # UUID stored as string; indexed for O(1) look-up on every request
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    # Copy of the JWT exp claim — used by purge-token-blacklist CLI to prune old rows
    expires_at = db.Column(db.DateTime, nullable=False)

    user = db.relationship("User", foreign_keys=[user_id], backref="revoked_tokens")

    def __repr__(self):
        return f"<TokenBlacklist jti={self.jti} user={self.user_id}>"


class RefreshToken(db.Model):
    """Server-side refresh token store.

    One row per issued refresh token.  On each use the old token is revoked
    and a fresh pair is issued (rotation).  On logout the token is revoked.
    Rows with ``revoked=True`` can be pruned once ``expires_at`` has passed.
    """
    __tablename__ = "refresh_tokens"
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    issued_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked = db.Column(db.Boolean, default=False, nullable=False, index=True)

    user = db.relationship("User", foreign_keys=[user_id], backref="refresh_tokens")

    def __repr__(self):
        return f"<RefreshToken jti={self.jti} user={self.user_id} revoked={self.revoked}>"


class AuditLog(db.Model):
    """Audit trail for tracking changes to entities."""
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    operator = db.Column(db.String(128), nullable=False)  # User who performed the action
    operation = db.Column(db.String(64), nullable=False)  # create, update, delete, merge
    entity_type = db.Column(db.String(64), nullable=False)  # client, policy, etc.
    entity_id = db.Column(db.String(128), nullable=False)  # ID of affected entity
    changes = db.Column(db.Text, nullable=True)  # JSON string of changes
    note = db.Column(db.Text, nullable=True)  # Additional notes
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<AuditLog {self.operation} {self.entity_type}:{self.entity_id} by {self.operator}>"


# Seed data for TaxCategory
TAX_CATEGORIES_SEED = [
    {'value': '', 'label': 'None', 'category_group': None, 'display_order': 0},
    {'value': 'advertising', 'label': 'T2125 - Advertising', 'category_group': 'T2125', 'display_order': 1},
    {'value': 'meals', 'label': 'T2125 - Meals & Entertainment', 'category_group': 'T2125', 'display_order': 2},
    {'value': 'insurance', 'label': 'T2125 - Business Insurance', 'category_group': 'T2125', 'display_order': 3},
    {'value': 'interest', 'label': 'T2125 - Interest & Bank Charges', 'category_group': 'T2125', 'display_order': 4},
    {'value': 'office', 'label': 'T2125 - Office Expenses', 'category_group': 'T2125', 'display_order': 5},
    {'value': 'supplies', 'label': 'T2125 - Supplies', 'category_group': 'T2125', 'display_order': 6},
    {'value': 'telephone', 'label': 'T2125 - Telephone & Internet', 'category_group': 'T2125', 'display_order': 7},
    {'value': 'travel', 'label': 'T2125 - Travel', 'category_group': 'T2125', 'display_order': 8},
    {'value': 'utilities', 'label': 'T2125 - Utilities', 'category_group': 'T2125', 'display_order': 9},
    {'value': 'professional', 'label': 'T2125 - Professional Fees', 'category_group': 'T2125', 'display_order': 10},
    {'value': 'rent', 'label': 'T2125 - Rent', 'category_group': 'T2125', 'display_order': 11},
    {'value': 'other', 'label': 'T2125 - Other Business Expense', 'category_group': 'T2125', 'display_order': 12},
    {'value': 'vehicle_fuel', 'label': 'Business Vehicle - Fuel (Gasoline, Oil)', 'category_group': 'vehicle', 'display_order': 13},
    {'value': 'vehicle_insurance', 'label': 'Business Vehicle - Insurance', 'category_group': 'vehicle', 'display_order': 14},
    {'value': 'vehicle_license', 'label': 'Business Vehicle - License & Registration', 'category_group': 'vehicle', 'display_order': 15},
    {'value': 'vehicle_maintenance', 'label': 'Business Vehicle - Maintenance & Repairs', 'category_group': 'vehicle', 'display_order': 16},
    {'value': 'vehicle_interest', 'label': 'Business Vehicle - Interest on Vehicle Loan', 'category_group': 'vehicle', 'display_order': 17},
    {'value': 'vehicle_lease', 'label': 'Business Vehicle - Lease Payments', 'category_group': 'vehicle', 'display_order': 18},
    {'value': 'home_heat', 'label': 'Business Use of Home - Heat', 'category_group': 'home', 'display_order': 19},
    {'value': 'home_electricity', 'label': 'Business Use of Home - Electricity', 'category_group': 'home', 'display_order': 20},
    {'value': 'home_insurance', 'label': 'Business Use of Home - Insurance', 'category_group': 'home', 'display_order': 21},
    {'value': 'home_maintenance', 'label': 'Business Use of Home - Maintenance', 'category_group': 'home', 'display_order': 22},
    {'value': 'home_mortgage_interest', 'label': 'Business Use of Home - Mortgage Interest', 'category_group': 'home', 'display_order': 23},
    {'value': 'home_property_tax', 'label': 'Business Use of Home - Property Tax', 'category_group': 'home', 'display_order': 24},
    {'value': 'home_rent', 'label': 'Business Use of Home - Rent', 'category_group': 'home', 'display_order': 25},
    {'value': 'home_other', 'label': 'Business Use of Home - Other', 'category_group': 'home', 'display_order': 26},
]


def seed_tax_categories():
    """Seed tax categories if not already present."""
    if TaxCategory.query.count() == 0:
        for cat_data in TAX_CATEGORIES_SEED:
            cat = TaxCategory(**cat_data)
            db.session.add(cat)
        db.session.commit()
        
# Insurance companies seed list
INSURANCE_COMPANIES_SEED = [
    "Aviva",
    "Heartland",
    "Intact",
    "SGI",
    "Coachman",
    "CAA",
    "Gore Mutual",
    "Pembridge",
    "Economical Insurance",
    "Echelon",
    "Pafco",
    "Wawanesa",
    "Totten",
    "Unique Underwriting",
    "Max Insurance",
    "SWG Insurance",
    "Wynward Insurance",
    "SRIM Insurance Managers",
    "Forward Insurance",
    "Premier Marine",
    "Chutter",
    "PMU Speciality",
    "Excess Underwriting",
    "Vailo",
]


def seed_insurance_companies():
    """Insert missing insurance companies from INSURANCE_COMPANIES_SEED."""
    existing = {row.name for row in InsuranceCompany.query.with_entities(InsuranceCompany.name).all()}
    to_add = [InsuranceCompany(name=name) for name in INSURANCE_COMPANIES_SEED if name not in existing]
    if to_add:
        db.session.add_all(to_add)
        db.session.commit()
        

CONTACTS_SEED = [
    {
        "name": "Honda Canada Finance",
        "address1": "600-175 Commerce Valley Drive West",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Hyundai Captial Lease",
        "address1": "600-175 Commerce Valley Dr West",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Royal Bank of Canada",
        "address1": "10 York Mills Road",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M2P0A2",
    },
    {
        "name": "The Bank of Nova Scotia",
        "address1": "4715 Tahoe Blvd",
        "address2": None,
        "city": "Mississauga",
        "province": "ON",
        "postal_code": "L4W0B4",
    },
    {
        "name": "HYUNDAI CAPITAL CANADA INC",
        "address1": "601-175 COMMERCE VALLEY DR. W",
        "address2": None,
        "city": "Thornhill",
        "province": "ON",
        "postal_code": "L3T7P6",
    },
    {
        "name": "Vault Credit Corporation",
        "address1": "41 Scarsdale Road Unit 5",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M3B2R2",
    },
    {
        "name": "CIBC Auto Finance",
        "address1": "PO BOX 700 STN A",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5W1G2",
    },
    {
        "name": "Mercedes-Benz Financial Services",
        "address1": "2680 Matheson Blvd East Suite 500",
        "address2": None,
        "city": "Mississauga",
        "province": "ON",
        "postal_code": "L4W0A5",
    },
    {
        "name": "GM Financial Canada Leasing Ltd.",
        "address1": "Box 9550 STN T CSC",
        "address2": None,
        "city": "Ottawa",
        "province": "ON",
        "postal_code": "K1G3V2",
    },
    {
        "name": "TD Auto Finance",
        "address1": "PO BOX 4086 STN A",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5W5K3",
    },
]


def seed_contacts():
    """Insert missing contacts from CONTACTS_SEED into contacts table."""
    existing = {row.name for row in AdditionalInterest.query.with_entities(AdditionalInterest.name).all()}
    to_add = [
        AdditionalInterest(
            name=item["name"],
            address1=item["address1"],
            address2=item.get("address2"),
            city=item["city"],
            province=item["province"],
            postal_code=item["postal_code"],
        )
        for item in CONTACTS_SEED
        if item["name"] not in existing
    ]
    if to_add:
        db.session.add_all(to_add)
        db.session.commit()


# =============================================================================
# DOCUMENT MANAGEMENT SYSTEM
# =============================================================================

class DocumentCategory(db.Model):
    """Categories for organizing documents (tags, not folders)."""
    __tablename__ = "document_categories"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)
    category_type = db.Column(db.String(50), default='client_document', nullable=False, index=True)  # client_document, tax_document, general
    requires_policy = db.Column(db.Boolean, default=False)  # If true, policy_id must be provided
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    # Relationships
    documents = db.relationship('Document', back_populates='category', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category_type': self.category_type,
            'requires_policy': self.requires_policy,
            'sort_order': self.sort_order,
            'is_active': self.is_active,
            'document_count': self.documents.count(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f"<DocumentCategory {self.name}>"

# this is for general templates not for commercial applicaitons
class DocumentTemplate(db.Model):
    """Template for generating documents with custom field mappings."""
    __tablename__ = "document_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, unique=True)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)
    
    # Storage
    template_filename = db.Column(db.String(255), nullable=False)
    template_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    uploaded_by = db.Column(db.String(128))
    
    # Template type: 'docx' (Word/Jinja2) or 'pdf_form' (AcroForm PDF filled via pdftk)
    template_type = db.Column(db.String(20), nullable=False, default='docx', server_default='docx')

    # Configuration — single source of truth for database_fields, custom_fields,
    # and extracted_variables. Native JSON (not a hand-encoded Text column).
    field_mappings = db.Column(db.JSON, nullable=False, default=dict)

    # Explicit hook for code that needs to find "the" template for a specific
    # system purpose (e.g. the shared change-letter template) instead of
    # string-matching against the free-text `category` field.
    # NULL = plain client document template, no special behavior.
    template_purpose = db.Column(db.String(50), nullable=True, index=True)
    
    # Settings
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    requires_policy = db.Column(db.Boolean, default=False, nullable=False)
    default_filename_pattern = db.Column(db.String(255))
    
    # Certificate-specific settings (controls what's shown during generation)
    show_coverages = db.Column(db.Boolean, default=False, nullable=False)  # Show commercial coverage display
    show_certificate_holder = db.Column(db.Boolean, default=False, nullable=False)  # Show certificate holder search
    show_named_insured = db.Column(db.Boolean, default=False, nullable=False)  # Show named insured search

    # Optional policy type filter — limits the policy dropdown during generation
    # e.g. 'auto', 'home', 'commercial' (case-insensitive substring match against line_of_business)
    # NULL = no filter, show all policies
    policy_type = db.Column(db.String(50), nullable=True)

    # Explicit assignment to a single CoverageTemplate — when set, the field-mapping
    # picker scopes the v2 commercial coverage field list to only this template's
    # assigned components (instead of every FormComponent in the builder), and hides
    # the legacy commercial_coverage/commercial_application sources entirely.
    # NULL = unscoped (plain client document, sees everything, back-compat default).
    coverage_template_id = db.Column(db.Integer, db.ForeignKey("coverage_templates.id", ondelete="SET NULL"), nullable=True)
    coverage_template = db.relationship("CoverageTemplate", foreign_keys=[coverage_template_id])
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    version = db.Column(db.Integer, default=1, nullable=False)
    
    # Relationships
    documents = db.relationship('Document', back_populates='template')
    generation_logs = db.relationship('DocumentGenerationLog', back_populates='template', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f"<DocumentTemplate {self.name}>"


# ─── Commercial App Sign-off Library ─────────────────────────────────────────

class CommAppSignOff(db.Model):
    """Library of fillable .docx sign-off documents attached to commercial applications."""
    __tablename__ = "commapp_signoff_library"

    id                = db.Column(db.Integer, primary_key=True)
    name              = db.Column(db.String(200), nullable=False)
    description       = db.Column(db.Text)
    category          = db.Column(db.String(100), nullable=False, index=True)
    stored_path       = db.Column(db.Text, nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    placeholders      = db.Column(db.JSON, default=list)
    is_active         = db.Column(db.Boolean, default=True, nullable=False)
    order_priority    = db.Column(db.Integer, default=0, nullable=False)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at        = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<CommAppSignOff {self.name}>"


class DocumentGenerationLog(db.Model):
    """Log of all document generation attempts."""
    __tablename__ = "document_generation_log"
    
    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey('document_templates.id'), nullable=False, index=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='SET NULL'), nullable=True)
    client_customer_code = db.Column(db.String(6))
    policy_id = db.Column(db.Integer)
    generated_by = db.Column(db.String(128))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    field_values_snapshot = db.Column(db.Text)  # JSON
    success = db.Column(db.Boolean, nullable=False)
    error_message = db.Column(db.Text)
    
    # Relationships
    template = db.relationship('DocumentTemplate', back_populates='generation_logs')
    document = db.relationship('Document', foreign_keys=[document_id])
    
    def __repr__(self):
        return f"<DocumentGenerationLog {self.id} Template:{self.template_id} Success:{self.success}>"


class Document(db.Model):
    """Unified document storage for client documents and business/tax receipts."""
    __tablename__ = "documents"
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Client documents (insurance-related)
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("account.customer_code", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_term.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    policy_rewrite_quote_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_quotes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_rewrite_revision_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_revisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_rewrite_cancellation_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_cancellations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    # Business/tax documents (agent's own receipts)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    tax_category_id = db.Column(
        db.Integer,
        db.ForeignKey("tax_category.id"),
        nullable=True,
        index=True
    )
    expense_date = db.Column(db.Date, nullable=True, index=True)
    expense_amount = db.Column(db.Numeric(10, 2), nullable=True)
    
    # Template system
    template_id = db.Column(
        db.Integer,
        db.ForeignKey("document_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    policy_rewrite_document_template_id = db.Column(
        db.Integer,
        db.ForeignKey("policy_rewrite_document_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    # Common fields
    document_category_id = db.Column(
        db.Integer,
        db.ForeignKey("document_categories.id"),
        nullable=False
    )
    document_type = db.Column(db.String(50), nullable=False, default='client', index=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    uploaded_by = db.Column(db.String(128))
    uploaded_at = db.Column(db.Date, default=date.today, nullable=False, index=True)
    notes = db.Column(db.Text)
    metadata_json = db.Column(db.Text)  # JSON string for certificate holder, etc.
    
    # PDF version (auto-generated for non-PDF files)
    pdf_version_path = db.Column(db.Text, nullable=True)  # Path to generated PDF
    pdf_version_filename = db.Column(db.String(255), nullable=True)  # PDF filename
    pdf_generated_at = db.Column(db.DateTime, nullable=True)  # When PDF was created
    
    # Relationships
    category = db.relationship('DocumentCategory', back_populates='documents')
    client = db.relationship('Account', foreign_keys=[client_customer_code])
    policy = db.relationship('PolicyTerm', foreign_keys=[policy_id])
    policy_rewrite_quote = db.relationship(
        "PolicyRewriteQuote", foreign_keys=[policy_rewrite_quote_id],
    )
    policy_rewrite_revision = db.relationship(
        "PolicyRewriteRevision", foreign_keys=[policy_rewrite_revision_id],
    )
    policy_rewrite_cancellation = db.relationship(
        "PolicyRewriteCancellation", foreign_keys=[policy_rewrite_cancellation_id],
    )
    user = db.relationship('User', foreign_keys=[user_id])
    tax_category = db.relationship('TaxCategory', foreign_keys=[tax_category_id])
    template = db.relationship('DocumentTemplate', back_populates='documents')
    rewrite_template = db.relationship(
        "PolicyRewriteDocumentTemplate",
        foreign_keys=[policy_rewrite_document_template_id],
        back_populates="documents",
    )
    
    def to_dict(self, include_metadata=False):
        """Convert document to dictionary.
        
        Args:
            include_metadata: If True, parse and include metadata_json
        """
        result = {
            'id': self.id,
            'document_type': self.document_type,
            'filename': self.filename,
            'stored_filename': self.stored_filename,
            'file_path': self.file_path,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'uploaded_by': self.uploaded_by,
            'uploaded_at': self.uploaded_at.isoformat() if self.uploaded_at else None,
            'notes': self.notes,
        }
        
        # Add client document fields
        if self.document_type == 'client':
            result['client_customer_code'] = self.client_customer_code
            result['policy_id'] = self.policy_id
            result['policy_rewrite_quote_id'] = self.policy_rewrite_quote_id
            result['policy_rewrite_revision_id'] = self.policy_rewrite_revision_id
            result['policy_rewrite_cancellation_id'] = self.policy_rewrite_cancellation_id
            result['policy_rewrite_document_template_id'] = self.policy_rewrite_document_template_id
            if self.policy_rewrite_revision:
                result['policy_number'] = (
                    self.policy_rewrite_revision.contract_snapshot or {}
                ).get('policy_number')
            elif self.policy_rewrite_cancellation:
                result['policy_number'] = (
                    self.policy_rewrite_cancellation.contract_snapshot or {}
                ).get('policy_number')
            else:
                result['policy_number'] = self.policy.policy_number if self.policy else None
        
        # Add business/tax document fields
        elif self.document_type == 'business':
            result['user_id'] = self.user_id
            result['tax_category_id'] = self.tax_category_id
            result['expense_date'] = self.expense_date.isoformat() if self.expense_date else None
            result['expense_amount'] = float(self.expense_amount) if self.expense_amount else None
            
            # Include tax category details
            if self.tax_category:
                result['tax_category'] = {
                    'id': self.tax_category.id,
                    'value': self.tax_category.value,
                    'label': self.tax_category.label,
                    'category_group': self.tax_category.category_group,
                }
        
        # Add category details
        if self.category:
            result['category'] = self.category.to_dict()
            result['category_name'] = self.category.name
            result['document_category_id'] = self.document_category_id
        
        # Add metadata if requested
        if include_metadata and self.metadata_json:
            import json
            try:
                result['metadata'] = json.loads(self.metadata_json)
            except (json.JSONDecodeError, TypeError):
                result['metadata'] = None
        
        # Add PDF version info
        result['has_pdf_version'] = bool(self.pdf_version_path)
        if self.pdf_version_path:
            result['pdf_version_path'] = self.pdf_version_path
            result['pdf_version_filename'] = self.pdf_version_filename
        
        return result
    
    def __repr__(self):
        return f"<Document {self.id}: {self.filename} ({self.document_type})>"


# =============================================================================
# SYSTEM SETTINGS
# =============================================================================

class TestAccountReset(db.Model):
    """Durable file cleanup receipt; deliberately survives deletion of its Account."""
    __tablename__ = "test_account_resets"

    id = db.Column(db.String(36), primary_key=True)
    customer_code = db.Column(db.String(6), nullable=False, index=True)
    file_manifest = db.Column(db.JSON, nullable=False)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class SystemSettings(db.Model):
    """Application-wide configuration settings."""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=True)
    value_type = db.Column(db.String(32), nullable=False)  # string, int, float, bool, json
    category = db.Column(db.String(64), nullable=False, index=True)  # documents, certificates, system, etc.
    description = db.Column(db.String(512), nullable=True)
    is_editable = db.Column(db.Boolean, default=True, nullable=False)  # Some settings shouldn't be changed via UI
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_typed_value(self):
        """Convert stored value to appropriate Python type."""
        if self.value is None:
            return None
        if self.value_type == 'int':
            return int(self.value)
        elif self.value_type == 'float':
            return float(self.value)
        elif self.value_type == 'bool':
            return self.value.lower() in ('true', '1', 'yes')
        elif self.value_type == 'json':
            import json
            return json.loads(self.value)
        return self.value
    
    def set_typed_value(self, val):
        """Convert Python value to string for storage."""
        if val is None:
            self.value = None
        elif self.value_type == 'json':
            import json
            self.value = json.dumps(val)
        else:
            self.value = str(val)
    
    def to_dict(self):
        return {
            'id': self.id,
            'key': self.key,
            'value': self.get_typed_value(),
            'value_type': self.value_type,
            'category': self.category,
            'description': self.description,
            'is_editable': self.is_editable,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def __repr__(self):
        return f"<SystemSettings {self.key}={self.get_typed_value()}>"

# This is for commercial application templates only, not for general document generation
class CommAppDocumentTemplate(db.Model):
    """
    Uploadable Word document templates for dynamic document generation.
    Renamed from CommercialDocumentTemplate to avoid collision with general DocumentTemplate.
    """
    __tablename__ = "commapp_document_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)  # 'commercial_application', 'certificate', 'letter'
    
    # File storage
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    
    # Version control
    version = db.Column(db.Integer, default=1)
    is_active = db.Column(db.Boolean, default=True, index=True)
    parent_template_id = db.Column(db.Integer, db.ForeignKey("commapp_document_templates.id"), nullable=True)
    
    # Auto-detected metadata
    placeholder_count = db.Column(db.Integer, default=0)
    placeholders = db.Column(db.JSON)  # List of all {{placeholders}} found
    template_type = db.Column(db.String(20), default='docx')  # 'docx' or 'pdf_form'
    
    # Audit
    uploaded_by = db.Column(db.String(100))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    parent = db.relationship("CommAppDocumentTemplate", remote_side=[id], backref="versions")
    
    def __repr__(self):
        return f"<CommAppDocumentTemplate {self.id} '{self.name}' v{self.version}>"
    
    # Serialization: Use CommAppDocumentTemplateSchema from app.api.schemas


class FormComponent(db.Model):
    """
    Reusable form sections (granular building blocks within wizard steps).
    Renamed from SectionLibrary for clarity.
    """
    __tablename__ = "commapp_form_components"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    display_label = db.Column(db.String(200))  # label shown inside the application form
    category = db.Column(db.String(100), index=True)  # for grouping in the library
    description = db.Column(db.Text)
    section_type = db.Column(db.String(50), index=True)  # 'form', 'table', 'repeater', 'conditional'
    
    # Vue component reference
    vue_component_name = db.Column(db.String(200))
    
    # Field schema (defines data structure and validation)
    field_schema = db.Column(db.JSON, nullable=False)
    
    # Template placeholder mapping
    placeholder_map = db.Column(db.JSON)
    
    # Reusability tracking
    usage_count = db.Column(db.Integer, default=0)
    used_in_components = db.Column(db.JSON)  # List of component codes using this
    
    # UI configuration
    icon = db.Column(db.String(50))
    default_props = db.Column(db.JSON)
    
    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<FormComponent {self.id} '{self.code}' ({self.section_type})>"
    
    # Serialization: Use FormComponentSchema from app.api.schemas


class TemplateSection(db.Model):
    """
    A section (tab) within a CoverageTemplate, composed of form components.
    Previously named WizardStep/ApplicationComponent.
    """
    __tablename__ = "template_sections"
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)  # 'core', 'coverage', 'exposure'
    
    # Section composition (sections are linked via component_sections table)
    
    # Template placeholder mapping (aggregate of all sections)
    placeholder_map = db.Column(db.JSON)
    
    # Dependencies
    depends_on_components = db.Column(db.JSON)  # List of component codes that must come first
    
    # UI
    icon = db.Column(db.String(50))
    order_priority = db.Column(db.Integer, default=100)

    # If True, this step is an optional "specialty" tab (e.g. Roofing, Automotive Shop)
    # that is not part of any CoverageTemplate's default section_config — it is instead
    # offered via the "Insert Specialty Step" picker on the Commercial Coverage v2 page.
    is_specialty = db.Column(db.Boolean, default=False, nullable=False, index=True)

    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    form_components = db.relationship(
        "FormComponent",
        secondary="template_section_components",
        backref="wizard_steps",
        overlaps="step_links,wizard_step,form_component,step_links"
    )
    
    # Direct access to the association objects (links)
    step_links = db.relationship(
        "TemplateSectionComponents",
        backref=db.backref("wizard_step", overlaps="form_components,wizard_steps"),
        cascade="all, delete-orphan",
        order_by="TemplateSectionComponents.order_position",
        overlaps="form_components,wizard_steps"
    )
    
    def __repr__(self):
        return f"<TemplateSection {self.id} '{self.code}'>"
    
    # Serialization: Use TemplateSectionSchema from app.api.schemas


class TemplateSectionComponents(db.Model):
    """
    Junction table linking template sections to their form component building blocks.
    Previously named StepComponents/ComponentSection.
    """
    __tablename__ = "template_section_components"
    
    id = db.Column(db.Integer, primary_key=True)
    wizard_step_id = db.Column(db.Integer, db.ForeignKey("template_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    form_component_id = db.Column(db.Integer, db.ForeignKey("commapp_form_components.id"), nullable=False, index=True)
    
    # Configuration
    order_position = db.Column(db.Integer, default=0)
    is_required = db.Column(db.Boolean, default=False)
    conditional_logic = db.Column(db.JSON)  # Show section if condition met

    # Explicit relationships for Marshmallow Nested fields
    form_component = db.relationship(
        "FormComponent",
        backref=db.backref("step_links", cascade="all, delete-orphan", overlaps="form_components,wizard_steps"),
        overlaps="form_components,wizard_steps"
    )
    
    # Unique constraint
    __table_args__ = (
        db.UniqueConstraint('wizard_step_id', 'form_component_id', name='_step_component_uc'),
    )
    
    def __repr__(self):
        return f"<TemplateSectionComponents wizard_step={self.wizard_step_id} form_component={self.form_component_id}>"
    
    # Serialization: Use TemplateSectionComponentsSchema from app.api.schemas


class CoverageTemplate(db.Model):
    """
    A hand-built, admin-controlled coverage page template for a line of business.
    Defines the set of TemplateSections (tabs) rendered on the Coverage page.
    Previously named ApplicationType.
    """
    __tablename__ = "coverage_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # Template reference
    template_id = db.Column(db.Integer, db.ForeignKey("commapp_document_templates.id"), nullable=True)
    
# Section configuration
    enabled_components = db.Column(db.JSON, nullable=False)  # List of FormComponent IDs, enabled order
    required_components = db.Column(db.JSON)  # TemplateSection IDs that must be completed
    optional_components = db.Column(db.JSON)  # TemplateSection IDs that can be skipped

    # Coverage configuration
    available_coverages = db.Column(db.JSON)  # List of coverage codes
    default_coverages = db.Column(db.JSON)  # Pre-selected coverages
    
    # UI configuration
    step_order = db.Column(db.JSON)  # Custom section ordering
    section_config = db.Column(db.JSON)  # {"steps": [{"step_id": int, "name": str, "components": [int]}]} — per-section FormComponent selection
    category = db.Column(db.String(100), nullable=True, index=True)

    # If True, this is the default CoverageTemplate used for policies whose
    # LineOfBusiness.name matches `category` (or the global fallback default
    # when `category` is None). Enforced unique-per-category in the API layer.
    is_default = db.Column(db.Boolean, default=False, nullable=False, index=True)

    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    template = db.relationship("CommAppDocumentTemplate", backref="coverage_templates")
    
    def __repr__(self):
        return f"<CoverageTemplate {self.id} '{self.code}'>"
    
    # Serialization: Use CoverageTemplateSchema from app.api.schemas


# =============================================================================
# ORGANIZATIONAL STRUCTURE & COMMISSION SYSTEM
# =============================================================================

class Brokerage(db.Model):
    """Top-level organization entity"""
    __tablename__ = 'brokerages'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, index=True)
    legal_name = db.Column(db.String(255))
    tax_id = db.Column(db.String(50))
    
    # Address
    address_line1 = db.Column(db.String(255))
    address_line2 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    province = db.Column(db.String(2))
    postal_code = db.Column(db.String(10))
    country = db.Column(db.String(2), nullable=False, default='CA')
    
    # Contact
    phone = db.Column(db.String(20))
    email = db.Column(db.String(255))
    website = db.Column(db.String(255))
    
    # Branding
    logo_url = db.Column(db.String(500))
    primary_color = db.Column(db.String(7))
    
    # Default settings
    default_commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'))
    settings = db.Column(db.JSON)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    branches = db.relationship('Branch', backref='brokerage', lazy='dynamic', foreign_keys='Branch.brokerage_id')
    users = db.relationship('User', backref='brokerage', lazy='dynamic', foreign_keys='User.brokerage_id')
    
    def __repr__(self):
        return f'<Brokerage {self.name}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'legal_name': self.legal_name,
            'tax_id': self.tax_id,
            'address_line1': self.address_line1,
            'address_line2': self.address_line2,
            'city': self.city,
            'province': self.province,
            'postal_code': self.postal_code,
            'country': self.country,
            'phone': self.phone,
            'email': self.email,
            'website': self.website,
            'logo_url': self.logo_url,
            'primary_color': self.primary_color,
            'default_commission_structure_id': self.default_commission_structure_id,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    @property
    def total_branches(self):
        """Count of active branches"""
        return self.branches.filter_by(is_active=True).count()
    
    @property
    def active_users(self):
        """Count of active users"""
        return self.users.filter_by(active=True).count()


class Branch(db.Model):
    """Branch/office entity"""
    __tablename__ = 'branches'
    
    id = db.Column(db.Integer, primary_key=True)
    brokerage_id = db.Column(db.Integer, db.ForeignKey('brokerages.id', ondelete='CASCADE'), nullable=False, index=True)
    office_code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    name = db.Column(db.String(255), nullable=False)
    
    # Address
    address1 = db.Column(db.String(255))
    address2 = db.Column(db.String(255))
    city = db.Column(db.String(100))
    province = db.Column(db.String(2))
    postal_code = db.Column(db.String(10))
    
    # Contact
    phone = db.Column(db.String(20))
    email = db.Column(db.String(255))
    
    # Management
    manager_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'))
    
    # Hierarchy
    branch_type = db.Column(db.String(20), nullable=False, default='standard')
    parent_branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'))
    
    # Accounting
    cost_center_code = db.Column(db.String(50))
    region = db.Column(db.String(100))
    separate_accounting = db.Column(db.Boolean, nullable=False, default=False)
    bank_account = db.Column(db.String(100))
    
    # Operations
    operating_hours = db.Column(db.JSON)
    target_monthly_revenue = db.Column(db.Numeric(12, 2))
    target_monthly_policies = db.Column(db.Integer)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.Date, nullable=False, default=date.today)
    updated_at = db.Column(db.Date, nullable=False, default=date.today, onupdate=date.today)
    
    # Relationships
    users = db.relationship('User', backref='branch', lazy='dynamic', foreign_keys='User.branch_id')
    policy_terms = db.relationship('PolicyTerm', backref='branch', lazy='dynamic', foreign_keys='PolicyTerm.branch_id')
    parent_branch = db.relationship('Branch', remote_side=[id], backref='sub_branches')
    
    def __repr__(self):
        return f'<Branch {self.office_code} - {self.name}>'
    
    def to_dict(self, include_users=False):
        data = {
            'id': self.id,
            'brokerage_id': self.brokerage_id,
            'office_code': self.office_code,
            'name': self.name,
            'address1': self.address1,
            'address2': self.address2,
            'city': self.city,
            'province': self.province,
            'postal_code': self.postal_code,
            'phone': self.phone,
            'email': self.email,
            'manager_user_id': self.manager_user_id,
            'commission_structure_id': self.commission_structure_id,
            'branch_type': self.branch_type,
            'parent_branch_id': self.parent_branch_id,
            'cost_center_code': self.cost_center_code,
            'region': self.region,
            'separate_accounting': self.separate_accounting,
            'target_monthly_revenue': float(self.target_monthly_revenue) if self.target_monthly_revenue else None,
            'target_monthly_policies': self.target_monthly_policies,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        
        if include_users:
            data['users_count'] = self.users.filter_by(active=True).count()
        
        return data


class CommissionStructure(db.Model):
    """Three-way commission split definition"""
    __tablename__ = 'commission_structures'
    __table_args__ = (
        CheckConstraint(
            "brokerage_percentage + branch_percentage + user_percentage = 100.00",
            name="ck_commission_structure_total_100",
        ),
        CheckConstraint(
            "brokerage_percentage BETWEEN 0 AND 100 "
            "AND branch_percentage BETWEEN 0 AND 100 "
            "AND user_percentage BETWEEN 0 AND 100",
            name="ck_commission_structure_percentages_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_commission_structure_dates",
        ),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    code = db.Column(db.String(50), nullable=False, unique=True, index=True)
    description = db.Column(db.Text)
    
    # Three-way split (must sum to 100%)
    brokerage_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    branch_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    user_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    
    # Status
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    
    # Applicability
    transaction_types = db.Column(db.String(100))  # CSV: NBS,RWL,etc
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'))  # User-specific
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'))  # Branch-specific
    
    # Dates
    effective_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    
    # Audit
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Relationships
    calculations = db.relationship('CommissionCalculation', backref='structure', lazy='dynamic')
    
    def __repr__(self):
        return f'<CommissionStructure {self.code} - {self.name}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'description': self.description,
            'brokerage_percentage': float(self.brokerage_percentage),
            'branch_percentage': float(self.branch_percentage),
            'user_percentage': float(self.user_percentage),
            'is_active': self.is_active,
            'is_default': self.is_default,
            'transaction_types': self.transaction_types,
            'user_id': self.user_id,
            'branch_id': self.branch_id,
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def calculate_for_premium(self, total_commission):
        """Apply three-way split to total commission"""
        return {
            'brokerage_amount': total_commission * (self.brokerage_percentage / Decimal('100')),
            'branch_amount': total_commission * (self.branch_percentage / Decimal('100')),
            'user_amount': total_commission * (self.user_percentage / Decimal('100'))
        }
    
    def is_applicable(self, transaction_type, check_date):
        """Check if structure applies to transaction type and date"""
        # Check transaction types (CSV field)
        if self.transaction_types:
            types = [t.strip() for t in self.transaction_types.split(',')]
            if transaction_type not in types:
                return False
        
        # Check effective date
        if self.effective_date and check_date < self.effective_date:
            return False
        
        # Check end date
        if self.end_date and check_date > self.end_date:
            return False
        
        return True


class CommissionCalculation(db.Model):
    """Audit record of commission calculation"""
    __tablename__ = 'commission_calculations'
    
    id = db.Column(db.Integer, primary_key=True)
    # NOTE: this model is superseded by CommissionAllocation (one row per recipient per
    # PolicyTransaction) and is no longer written to. policy_event_id is kept as a plain
    # (non-FK) historical column since the policy_event table it referenced was dropped
    # in the Phase C cutover.
    policy_event_id = db.Column(db.Integer, index=True)
    policy_id = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='CASCADE'), nullable=False, index=True)
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id'), nullable=True)
    
    # Calculation inputs
    premium = db.Column(db.Numeric(12, 2), nullable=False)
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    
    # Calculation results
    total_commission = db.Column(db.Numeric(12, 2), nullable=False)
    brokerage_amount = db.Column(db.Numeric(12, 2), nullable=False)
    branch_amount = db.Column(db.Numeric(12, 2), nullable=False)
    user_amount = db.Column(db.Numeric(12, 2), nullable=False)
    
    # Override tracking
    override_reason = db.Column(db.Text)
    
    # Audit
    calculated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    calculated_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    notes = db.Column(db.Text)
    
    # Relationships
    policy = db.relationship('PolicyTerm', backref=sa_backref('commission_calculations', passive_deletes=True), foreign_keys=[policy_id])
    
    def __repr__(self):
        return f'<CommissionCalculation {self.id} - ${self.total_commission}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'policy_event_id': self.policy_event_id,
            'policy_id': self.policy_id,
            'commission_structure_id': self.commission_structure_id,
            'premium': float(self.premium),
            'commission_rate': float(self.commission_rate),
            'total_commission': float(self.total_commission),
            'brokerage_amount': float(self.brokerage_amount),
            'branch_amount': float(self.branch_amount),
            'user_amount': float(self.user_amount),
            'override_reason': self.override_reason,
            'calculated_at': self.calculated_at.isoformat() if self.calculated_at else None,
            'calculated_by': self.calculated_by,
            'notes': self.notes,
            'breakdown': self.breakdown_summary()
        }
    
    def breakdown_summary(self):
        """Formatted breakdown of commission split"""
        if self.total_commission == 0:
            return {'total': 0, 'splits': []}
        
        return {
            'total': float(self.total_commission),
            'splits': [
                {
                    'recipient': 'Brokerage',
                    'amount': float(self.brokerage_amount),
                    'percentage': float(self.brokerage_amount / self.total_commission * 100)
                },
                {
                    'recipient': 'Branch',
                    'amount': float(self.branch_amount),
                    'percentage': float(self.branch_amount / self.total_commission * 100)
                },
                {
                    'recipient': 'Agent',
                    'amount': float(self.user_amount),
                    'percentage': float(self.user_amount / self.total_commission * 100)
                }
            ]
        }


class CommissionCompanyAgreement(db.Model):
    """Insurance company-specific commission rates"""
    __tablename__ = 'commission_company_agreements'
    __table_args__ = (
        CheckConstraint(
            "commission_rate BETWEEN 0 AND 1",
            name="ck_commission_company_agreements_rate_range",
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= effective_date",
            name="ck_commission_company_agreements_dates",
        ),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    insurance_company_id = db.Column(db.Integer, db.ForeignKey('insurance_company.id', ondelete='CASCADE'), nullable=False)
    line_of_business_id = db.Column(db.Integer, db.ForeignKey('policy_type.id', ondelete='CASCADE'), nullable=False)
    # Human-readable label for this agreement (e.g. "Standard", "Young Driver", "Fleet-5+")
    label = db.Column(db.String(100), nullable=True)
    # CSV of applicable transaction types (NBS, RWL); null means applies to all
    transaction_types = db.Column(db.String(100), nullable=True)
    
    # Rate and structure
    commission_rate = db.Column(db.Numeric(5, 4), nullable=False)
    criteria = db.Column(db.JSON)  # Advanced matching rules
    commission_structure_id = db.Column(db.Integer, db.ForeignKey('commission_structures.id', ondelete='SET NULL'))
    
    # Date range
    effective_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date)
    
    # Priority for conflicts
    priority = db.Column(db.Integer, nullable=False, default=0)
    
    # Audit
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Relationships
    insurance_company = db.relationship('InsuranceCompany', backref='commission_agreements')
    line_of_business = db.relationship('LineOfBusiness', backref='commission_agreements')
    
    def __repr__(self):
        return f'<CommissionCompanyAgreement {self.insurance_company_id} - {self.line_of_business_id}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'insurance_company_id': self.insurance_company_id,
            'line_of_business_id': self.line_of_business_id,
            'label': self.label,
            'transaction_types': self.transaction_types,
            'commission_rate': float(self.commission_rate),
            'criteria': self.criteria,
            'commission_structure_id': self.commission_structure_id,
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'priority': self.priority,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def matches_policy(self, insurance_company_id, line_of_business_id, transaction_type):
        """Check if agreement matches policy criteria"""
        if self.insurance_company_id != insurance_company_id:
            return False
        if self.line_of_business_id != line_of_business_id:
            return False

        # Null transaction_types means agreement applies to all types
        if self.transaction_types is None:
            return True
        types = [t.strip() for t in self.transaction_types.split(',')]
        return transaction_type in types


# =============================================================================
# SEED DATA
# =============================================================================

LINE_OF_BUSINESS_SEED = [
    {"name": "Commercial",  "business_segment": "commercial"},
    {"name": "Auto",        "business_segment": "personal"},
    {"name": "Home",        "business_segment": "personal"},
    {"name": "Fleet",       "business_segment": "commercial"},
    {"name": "Boat",        "business_segment": "personal"},
    {"name": "Rental",      "business_segment": "personal"},
    {"name": "Garage",      "business_segment": "commercial"},
]


def seed_lines_of_business():
    """Insert missing lines of business from LINE_OF_BUSINESS_SEED.
    Also back-fills business_segment for any existing rows whose segment is NULL,
    using exact name matching first then substring fallback.
    """
    existing = {
        row.name: row
        for row in LineOfBusiness.query.all()
    }
    to_add = []
    for item in LINE_OF_BUSINESS_SEED:
        if item["name"] not in existing:
            to_add.append(LineOfBusiness(
                name=item["name"],
                business_segment=item.get("business_segment"),
            ))
        else:
            # Back-fill segment on existing rows if not yet set
            lob = existing[item["name"]]
            if lob.business_segment is None and item.get("business_segment"):
                lob.business_segment = item["business_segment"]

    # Substring fallback for any non-standard LOB names still unclassified
    _commercial_subs = ('commercial', 'fleet', 'garage', 'cgl', 'bop')
    _personal_subs = ('auto', 'home', 'boat', 'rental', 'tenant', 'life', 'travel')
    for lob in existing.values():
        if lob.business_segment is None:
            n = lob.name.lower()
            if any(s in n for s in _commercial_subs):
                lob.business_segment = 'commercial'
            elif any(s in n for s in _personal_subs):
                lob.business_segment = 'personal'

    if to_add:
        db.session.add_all(to_add)
    db.session.commit()


# Keep old name for any code that hasn't been updated yet
seed_policy_types = seed_lines_of_business


# =============================================================================
# BROKERAGE / BRANCH COMMISSION AGREEMENTS
# =============================================================================

class BrokerageBranchAgreement(db.Model):
    """
    Defines how the gross commission is split between the brokerage and a branch.

    Example: brokerage keeps 10% → branch gets 90% for NBS transactions.
    A separate row covers RWL (renewals).

    branch_percentage is implicit = 100 − brokerage_percentage.
    """
    __tablename__ = 'brokerage_branch_agreements'
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL')",
            name="ck_brokerage_branch_agreements_transaction_type",
        ),
        CheckConstraint(
            "brokerage_percentage BETWEEN 0 AND 100",
            name="ck_brokerage_branch_agreements_percentage_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_brokerage_branch_agreements_dates",
        ),
    )

    TRANSACTION_TYPES = ('NBS', 'RWL')

    id                  = db.Column(db.Integer, primary_key=True)
    brokerage_id        = db.Column(db.Integer, db.ForeignKey('brokerages.id', ondelete='CASCADE'),
                                    nullable=False, index=True)
    branch_id           = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'),
                                    nullable=False, index=True)
    transaction_type    = db.Column(db.String(10), nullable=False)   # NBS or RWL
    brokerage_percentage = db.Column(db.Numeric(5, 2), nullable=False)   # 0–100
    effective_date      = db.Column(db.Date, nullable=True)
    end_date            = db.Column(db.Date, nullable=True)
    is_active           = db.Column(db.Boolean, nullable=False, default=True)
    notes               = db.Column(db.String(512), nullable=True)
    created_at          = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by          = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'),
                                    nullable=True)

    # Relationships
    brokerage_rel = db.relationship('Brokerage', foreign_keys=[brokerage_id])
    branch_rel    = db.relationship('Branch', foreign_keys=[branch_id])

    def __repr__(self):
        return (f'<BrokerageBranchAgreement branch={self.branch_id} '
                f'{self.transaction_type} brokerage={self.brokerage_percentage}%>')

    @property
    def branch_percentage(self):
        """Branch keeps the remainder after the brokerage cut."""
        return Decimal('100') - (self.brokerage_percentage or Decimal('0'))

    def is_current(self, on_date=None):
        """Return True if this agreement is active on the given date (default: today)."""
        check = on_date or date.today()
        if not self.is_active:
            return False
        if self.effective_date and check < self.effective_date:
            return False
        if self.end_date and check > self.end_date:
            return False
        return True

    def to_dict(self):
        return {
            'id': self.id,
            'brokerage_id': self.brokerage_id,
            'branch_id': self.branch_id,
            'transaction_type': self.transaction_type,
            'brokerage_percentage': float(self.brokerage_percentage),
            'branch_percentage': float(self.branch_percentage),
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': self.is_active,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class UserCommissionAgreement(db.Model):
    """
    Defines what percentage of the total gross commission an individual
    user (agent, producer, branch owner) earns per transaction type.

    user_percentage is always out of 100% of total commission, not out of
    the branch's portion.

    Example: agent earns 65% of total commission on NBS.
    The branch entity retains: 100% − brokerage% − sum(all user%)  for that event.
    """
    __tablename__ = 'user_commission_agreements'
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('NBS', 'RWL')",
            name="ck_user_commission_agreements_transaction_type",
        ),
        CheckConstraint(
            "user_percentage BETWEEN 0 AND 100",
            name="ck_user_commission_agreements_percentage_range",
        ),
        CheckConstraint(
            "effective_date IS NULL OR end_date IS NULL OR end_date >= effective_date",
            name="ck_user_commission_agreements_dates",
        ),
    )

    id               = db.Column(db.Integer, primary_key=True)
    branch_id        = db.Column(db.Integer, db.ForeignKey('branches.id', ondelete='CASCADE'),
                                 nullable=False, index=True)
    user_id          = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                                 nullable=False, index=True)
    transaction_type = db.Column(db.String(10), nullable=False)   # NBS or RWL
    user_percentage  = db.Column(db.Numeric(5, 2), nullable=False)   # 0–100 of total
    effective_date   = db.Column(db.Date, nullable=True)
    end_date         = db.Column(db.Date, nullable=True)
    is_active        = db.Column(db.Boolean, nullable=False, default=True)
    # False = negative commission on cancellation is absorbed by branch/brokerage, not clawed back from agent
    allow_chargeback = db.Column(db.Boolean, nullable=False, default=True)
    notes            = db.Column(db.String(512), nullable=True)
    created_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by       = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'),
                                 nullable=True)

    # Relationships
    branch_rel = db.relationship('Branch', foreign_keys=[branch_id])
    user_rel   = db.relationship('User', foreign_keys=[user_id])

    def __repr__(self):
        return (f'<UserCommissionAgreement user={self.user_id} '
                f'branch={self.branch_id} {self.transaction_type} {self.user_percentage}%>')

    def is_current(self, on_date=None):
        check = on_date or date.today()
        if not self.is_active:
            return False
        if self.effective_date and check < self.effective_date:
            return False
        if self.end_date and check > self.end_date:
            return False
        return True

    def to_dict(self, include_user=False):
        d = {
            'id': self.id,
            'branch_id': self.branch_id,
            'user_id': self.user_id,
            'transaction_type': self.transaction_type,
            'user_percentage': float(self.user_percentage),
            'effective_date': self.effective_date.isoformat() if self.effective_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'is_active': self.is_active,
            'allow_chargeback': self.allow_chargeback,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if include_user and self.user_rel:
            u = self.user_rel
            full_name = (u.personal_info.full_name if u.personal_info else None) or ''
            d['user'] = {
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'full_name': full_name,
            }
        return d


# =============================================================================
# BILLING LEDGER
# =============================================================================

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
    
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(
        db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )

    # Relationships
    policy = db.relationship('PolicyTerm', backref=sa_backref('ledger_entries', passive_deletes=True), foreign_keys=[policy_id])
    policy_event_rel = db.relationship('PolicyTransaction', backref='ledger_entries', foreign_keys=[policy_event_id])
    insurance_company_rel = db.relationship('InsuranceCompany', foreign_keys=[insurance_company_id])

    def __repr__(self):
        return f'<BillingLedger {self.entry_type} {self.amount} policy={self.policy_id}>'


# =============================================================================
# POLICY TRANSACTION + COMMISSION ALLOCATION + POLICY CHANGE LOG
# Replaces: PolicyEvent, CommissionCalculation, BillingLedger (COMMISSION_EARNED)
# =============================================================================

class ReconciliationMixin:
    """Manual statement reconciliation (Earnings month-detail checkmark) —
    attests a transaction was checked against the insurer's printed statement.

    Reusable in place of hand-copying the same 3-column pattern per model
    (previously duplicated, with 3 subtly different shapes, across PolicyEvent,
    BillingLedger, and InsurerStatement). Kept orthogonal to any `status` field
    on the host model — reconciliation is a separate manual checkmark, not a
    lifecycle state.
    """
    reconciled = db.Column(db.Boolean, nullable=False, default=False)
    reconciled_at = db.Column(db.DateTime, nullable=True)

    @declared_attr
    def reconciled_by(cls):
        return db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    @declared_attr
    def reconciled_by_rel(cls):
        return db.relationship('User', foreign_keys=[cls.reconciled_by])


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
    created_at              = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at              = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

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


class CommissionAllocation(db.Model):
    """
    One row per recipient per PolicyTransaction: brokerage, branch, agent.
    Replaces the single-row CommissionCalculation (which baked all three
    amounts into columns on one row).

    agreement_snapshot freezes the rates at calculation time so the audit
    record is immutable even if agreements change later.
    """
    __tablename__ = 'commission_allocations'

    RECIPIENT_TYPES = ('brokerage', 'branch', 'agent')

    id                  = db.Column(db.Integer, primary_key=True)
    transaction_id      = db.Column(db.Integer, db.ForeignKey('policy_transactions.id', ondelete='CASCADE'), nullable=False, index=True)
    recipient_type      = db.Column(db.String(20), nullable=False)   # brokerage | branch | agent
    recipient_id        = db.Column(db.Integer, nullable=True)       # brokerage_id | branch_id | user_id
    percentage          = db.Column(db.Numeric(5, 2), nullable=False)
    amount              = db.Column(db.Numeric(12, 2), nullable=False)  # signed — negative on chargeback
    allow_chargeback    = db.Column(db.Boolean, nullable=False, default=True)
    # Immutable snapshot of agreement rates at calculation time
    agreement_snapshot  = db.Column(db.JSON, nullable=True)
    calculated_at       = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    calculated_by       = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    notes               = db.Column(db.Text, nullable=True)

    transaction         = db.relationship('PolicyTransaction', back_populates='allocations')

    __table_args__ = (
        db.UniqueConstraint('transaction_id', 'recipient_type', name='uq_commission_allocation_recipient'),
    )

    def __repr__(self):
        return f'<CommissionAllocation {self.recipient_type} {self.amount} tx={self.transaction_id}>'


# =============================================================================
# HOME POLICY DETAIL
# Replaces: HomeCoverage (JSON blob) with structured relational model.
# Supports three Ontario residential policy types with carrier-specific endorsements.
# =============================================================================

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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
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
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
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
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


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
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class PolicyRewriteTemplateVersion(db.Model):
    """Immutable copy of an admin-built coverage template used by rewrite contracts.

    Templates are edited live, so contracts reference the structure they were
    saved against. Rows are deduplicated by a hash of the structure.
    """
    __tablename__ = "policy_rewrite_template_versions"
    __table_args__ = (
        db.UniqueConstraint("structure_hash", name="uq_policy_rewrite_template_versions_hash"),
    )

    id = db.Column(db.Integer, primary_key=True)
    coverage_template_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    structure_hash = db.Column(db.String(64), nullable=False)
    structure = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class CoverageBuilderRewriteComponent(VersionedMixin, db.Model):
    """Isolated draft components for the Coverage Builder Rewrite."""
    __tablename__ = "coverage_builder_rewrite_components"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class CoverageBuilderRewriteVersion(db.Model):
    """Immutable published definition snapshot for the Coverage Builder Rewrite."""
    __tablename__ = "coverage_builder_rewrite_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "component_id", "number", name="uq_coverage_builder_rewrite_versions_component_number"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    component_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_components.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class CoverageBuilderRewritePage(VersionedMixin, db.Model):
    """Isolated draft page: an ordered list of pinned published component versions."""
    __tablename__ = "coverage_builder_rewrite_pages"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_pages_kind",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    kind = db.Column(db.String(20), nullable=False, default="standard")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class CoverageBuilderRewritePageVersion(db.Model):
    """Immutable published page snapshot; pins component versions, never copies them."""
    __tablename__ = "coverage_builder_rewrite_page_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "page_id", "number", name="uq_coverage_builder_rewrite_page_versions_page_number"
        ),
        CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_page_versions_kind",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    kind = db.Column(db.String(20), nullable=False)
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class CoverageBuilderRewriteForm(VersionedMixin, db.Model):
    """Isolated draft form: ordered pinned pages, visibility rules and offered specialty pages."""
    __tablename__ = "coverage_builder_rewrite_forms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class CoverageBuilderRewriteFormVersion(db.Model):
    """Immutable published form snapshot; pins page versions, never copies them."""
    __tablename__ = "coverage_builder_rewrite_form_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "form_id", "number", name="uq_coverage_builder_rewrite_form_versions_form_number"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_forms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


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


# ---------------------------------------------------------------------------
# Google Contacts
# ---------------------------------------------------------------------------

class GoogleContact(db.Model):
    """
    A contact synced from a user's Google account via the People API.
    Stores raw contact data and tracks whether it has been matched to a Client.
    """
    __tablename__ = 'google_contact'

    id                   = db.Column(db.Integer, primary_key=True)
    user_id              = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    # Google People API resource name — e.g. "people/c1234567890"
    google_resource_name = db.Column(db.String(256), nullable=False)

    display_name   = db.Column(db.String(256), nullable=True)
    given_name     = db.Column(db.String(128), nullable=True)
    family_name    = db.Column(db.String(128), nullable=True)
    organization   = db.Column(db.String(256), nullable=True)
    photo_url      = db.Column(db.String(512), nullable=True)

    # JSON arrays of {"value": "...", "type": "..."} dicts as returned by People API
    emails         = db.Column(db.JSON, nullable=True, default=list)
    phone_numbers  = db.Column(db.JSON, nullable=True, default=list)

    # Address (from Google People API addresses field)
    google_address1  = db.Column(db.String(256), nullable=True)
    google_city      = db.Column(db.String(128), nullable=True)
    google_province  = db.Column(db.String(64),  nullable=True)
    google_postal_code = db.Column(db.String(32), nullable=True)

    # Date of birth from Google People API birthdays field
    google_dob = db.Column(db.Date, nullable=True)

    synced_at      = db.Column(db.DateTime, nullable=True)

    # --- Client matching ---
    # match_status:  'pending' | 'approved' | 'rejected'
    match_status      = db.Column(db.String(32), nullable=False, default='pending', index=True)
    match_score       = db.Column(db.Float, nullable=True)   # 0–1 score of best auto-candidate
    # Legacy: customer_code of the approved client (plain string, FK constraint dropped in account_members migration)
    matched_client_id = db.Column(db.String(6),  nullable=True, index=True)
    # Legacy: best fuzzy-match candidate customer_code (plain string, FK constraint dropped)
    best_candidate_id = db.Column(db.String(6),  nullable=True)
    # New canonical link: the specific AccountMember this Google contact maps to
    matched_member_id = db.Column(
        db.Integer,
        db.ForeignKey('account_members.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )
    # Canonical link for insurer contacts: the specific InsuranceCompany this Google contact maps to
    matched_insurance_company_id = db.Column(
        db.Integer,
        db.ForeignKey('insurance_company.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user             = db.relationship('User', foreign_keys=[user_id], backref=db.backref('google_contacts', lazy='dynamic'))
    # matched_client_id and best_candidate_id are kept as plain string columns after the
    # account_members migration drops their FK constraints.  The canonical link direction
    # is now AccountMember.google_contact_id (many Google contacts → one member).
    matched_member   = db.relationship('AccountMember', foreign_keys=[matched_member_id], backref='google_contact_link')
    matched_insurance_company = db.relationship(
        'InsuranceCompany', foreign_keys=[matched_insurance_company_id], backref='google_contact_link'
    )

    __table_args__ = (
        db.UniqueConstraint('user_id', 'google_resource_name', name='uq_google_contact_user_resource'),
    )


class GoogleContactClient(db.Model):
    """
    Junction table: one GoogleContact may be linked to multiple Client files.
    E.g. Eduard's Google contact can link to both his personal client file
    and the Eclipse Roofing commercial file.
    """
    __tablename__ = 'google_contact_clients'

    id                = db.Column(db.Integer, primary_key=True)
    google_contact_id = db.Column(
        db.Integer,
        db.ForeignKey('google_contact.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    customer_code     = db.Column(
        db.String(6),
        db.ForeignKey('account.customer_code', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    # Optional human label to distinguish context, e.g. "personal" or "business"
    label             = db.Column(db.String(64), nullable=True)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('google_contact_id', 'customer_code', name='uq_gc_client_link'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'policy_id': self.policy_id,
            'policy_event_id': self.policy_event_id,
            'insurance_company_id': self.insurance_company_id,
            'entry_type': self.entry_type,
            'amount': float(self.amount),
            'entry_date': self.entry_date.isoformat() if self.entry_date else None,
            'statement_month': self.statement_month,
            'reconciled': self.reconciled,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# =============================================================================
# INSURER STATEMENTS  (Phase 2)
# =============================================================================

class InsurerStatement(db.Model):
    """
    A monthly statement received from an insurance company.

    Lifecycle:
        uploaded   → statement entered, items not yet matched
        in_review  → reconciliation in progress
        reconciled → all items matched and COMMISSION_RECEIVED ledger entries written
        discrepancy → closed with unresolved differences noted
    """
    __tablename__ = 'insurer_statements'

    STATUS_UPLOADED    = 'uploaded'
    STATUS_IN_REVIEW   = 'in_review'
    STATUS_RECONCILED  = 'reconciled'
    STATUS_DISCREPANCY = 'discrepancy'

    id = db.Column(db.Integer, primary_key=True)
    insurance_company_id = db.Column(
        db.Integer, db.ForeignKey('insurance_company.id', ondelete='CASCADE'),
        nullable=False, index=True
    )
    # YYYY-MM — the period this statement covers
    statement_month = db.Column(db.String(7), nullable=False, index=True)
    # Date printed on the document (optional)
    statement_date = db.Column(db.Date, nullable=True)

    # Totals as reported by the insurer
    reported_premium    = db.Column(db.Numeric(14, 2), nullable=True)
    reported_commission = db.Column(db.Numeric(14, 2), nullable=True)

    status       = db.Column(db.String(20), nullable=False, default='uploaded')
    file_name    = db.Column(db.String(255), nullable=True)
    notes        = db.Column(db.Text, nullable=True)

    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    uploaded_by   = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    reconciled_at = db.Column(db.DateTime, nullable=True)
    reconciled_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    __table_args__ = (
        db.UniqueConstraint('insurance_company_id', 'statement_month',
                            name='uq_statement_company_month'),
        CheckConstraint(
            "statement_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'",
            name="ck_insurer_statements_statement_month",
        ),
    )

    # Relationships
    insurance_company = db.relationship('InsuranceCompany', backref='statements',
                                        foreign_keys=[insurance_company_id])
    items = db.relationship('StatementItem', back_populates='statement',
                            cascade='all, delete-orphan')

    def __repr__(self):
        return f'<InsurerStatement {self.insurance_company_id} {self.statement_month} [{self.status}]>'

    @property
    def item_count(self):
        return len(self.items)

    @property
    def matched_count(self):
        return sum(1 for i in self.items if i.match_status != 'unmatched')

    @property
    def total_raw_commission(self):
        try:
            return float(sum(i.raw_commission or 0 for i in self.items))
        except Exception:
            return 0.0

    def to_dict(self, include_items=False):
        d = {
            'id': self.id,
            'insurance_company_id': self.insurance_company_id,
            'insurance_company_name': self.insurance_company.name if self.insurance_company else None,
            'statement_month': self.statement_month,
            'statement_date': self.statement_date.isoformat() if self.statement_date else None,
            'reported_premium': float(self.reported_premium) if self.reported_premium else None,
            'reported_commission': float(self.reported_commission) if self.reported_commission else None,
            'status': self.status,
            'file_name': self.file_name,
            'notes': self.notes,
            'item_count': self.item_count,
            'matched_count': self.matched_count,
            'total_raw_commission': self.total_raw_commission,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'reconciled_at': self.reconciled_at.isoformat() if self.reconciled_at else None,
        }
        if include_items:
            d['items'] = [i.to_dict() for i in self.items]
        return d


class StatementItem(db.Model):
    """
    A single line on an insurer statement.

    Raw fields hold what the insurer reported.
    Matched fields link to internal Policy / PolicyEvent records.
    discrepancy_amount = raw_commission − expected_commission (from matched event)
    """
    __tablename__ = 'statement_items'

    MATCH_UNMATCHED = 'unmatched'
    MATCH_AUTO      = 'auto'
    MATCH_MANUAL    = 'manual'

    id           = db.Column(db.Integer, primary_key=True)
    statement_id = db.Column(
        db.Integer, db.ForeignKey('insurer_statements.id', ondelete='CASCADE'),
        nullable=False, index=True
    )

    # Raw data as reported by insurer
    raw_policy_number    = db.Column(db.String(64), nullable=False)
    raw_transaction_type = db.Column(db.String(32), nullable=True)
    raw_premium          = db.Column(db.Numeric(12, 2), nullable=True)
    raw_commission_rate  = db.Column(db.Numeric(5, 4), nullable=True)
    raw_commission       = db.Column(db.Numeric(12, 2), nullable=False)
    raw_insured_name     = db.Column(db.String(256), nullable=True)

    # Matched internal records
    policy_id       = db.Column(db.Integer, db.ForeignKey('policy_term.id', ondelete='SET NULL'),      nullable=True, index=True)
    policy_event_id = db.Column(db.Integer, db.ForeignKey('policy_transactions.id'), nullable=True, index=True)

    match_status      = db.Column(db.String(20), nullable=False, default='unmatched')
    discrepancy_amount = db.Column(db.Numeric(12, 2), nullable=True)

    # Linked ledger entry (written on reconciliation)
    ledger_entry_id = db.Column(
        db.Integer, db.ForeignKey('billing_ledger.id', ondelete='SET NULL'), nullable=True
    )

    notes      = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    statement        = db.relationship('InsurerStatement', back_populates='items')
    policy_rel       = db.relationship('PolicyTerm',      foreign_keys=[policy_id])
    policy_event_rel = db.relationship('PolicyTransaction', foreign_keys=[policy_event_id])
    ledger_entry_rel = db.relationship('BillingLedger', foreign_keys=[ledger_entry_id])

    def __repr__(self):
        return f'<StatementItem {self.raw_policy_number} {self.raw_commission} [{self.match_status}]>'

    def to_dict(self):
        return {
            'id': self.id,
            'statement_id': self.statement_id,
            'raw_policy_number': self.raw_policy_number,
            'raw_transaction_type': self.raw_transaction_type,
            'raw_premium': float(self.raw_premium) if self.raw_premium else None,
            'raw_commission_rate': float(self.raw_commission_rate) if self.raw_commission_rate else None,
            'raw_commission': float(self.raw_commission),
            'raw_insured_name': self.raw_insured_name,
            'policy_id': self.policy_id,
            'policy_event_id': self.policy_event_id,
            'policy_number': self.policy_rel.policy_number if self.policy_rel else None,
            'match_status': self.match_status,
            'discrepancy_amount': float(self.discrepancy_amount) if self.discrepancy_amount else None,
            'ledger_entry_id': self.ledger_entry_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# =============================================================================
# AUTO POLICY MODULE (standalone — integration with Policy/Account is future)
# =============================================================================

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